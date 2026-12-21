import { env } from "../config/env";
import { apiRequest } from "./apiClient";

export async function fetchNotifications(unreadOnly = false) {
  const qs = unreadOnly ? "?unread_only=true" : "";
  return apiRequest(`/api/v1/notifications${qs}`);
}

export async function fetchUnreadCount() {
  return apiRequest("/api/v1/notifications/unread-count");
}

export async function markNotificationRead(notificationId) {
  return apiRequest(`/api/v1/notifications/${notificationId}/read`, {
    method: "PATCH",
  });
}

export async function markAllNotificationsRead() {
  return apiRequest("/api/v1/notifications/read-all", {
    method: "POST",
  });
}

export function buildNotificationWsUrl() {
  const base = (env.apiBaseUrl || window.location.origin).replace(/\/$/, "");
  const wsBase = base.replace(/^http/i, "ws");
  return `${wsBase}/api/v1/notifications/ws`;
}

/**
 * Open an authenticated WebSocket stream with automatic reconnection backoff.
 * Returns a cleanup function to close the socket and stop retries.
 */
export function openNotificationSocket({ onNotification, onStatusChange }) {
  if (typeof WebSocket === "undefined") {
    onStatusChange?.("unsupported");
    return () => {};
  }

  let closedByClient = false;
  let retryAttempt = 0;
  let socket = null;
  let reconnectTimer = null;
  let pingTimer = null;

  const clearTimers = () => {
    if (reconnectTimer) clearTimeout(reconnectTimer);
    if (pingTimer) clearInterval(pingTimer);
    reconnectTimer = null;
    pingTimer = null;
  };

  const connect = () => {
    if (closedByClient) return;
    onStatusChange?.("connecting");
    try {
      socket = new WebSocket(buildNotificationWsUrl());
    } catch {
      onStatusChange?.("disconnected");
      return;
    }

    socket.onopen = () => {
      retryAttempt = 0;
      onStatusChange?.("connected");
      pingTimer = setInterval(() => {
        if (socket && socket.readyState === WebSocket.OPEN) {
          socket.send("ping");
        }
      }, 25000);
    };

    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg?.event === "notification" && msg?.data) {
          onNotification?.(msg.data);
        }
      } catch {
        // Ignore malformed non-JSON control messages
      }
    };

    socket.onerror = () => {
      onStatusChange?.("error");
    };

    socket.onclose = () => {
      clearTimers();
      if (closedByClient) {
        onStatusChange?.("disconnected");
        return;
      }
      onStatusChange?.("reconnecting");
      const delayMs = Math.min(30000, 1500 * 2 ** retryAttempt);
      retryAttempt += 1;
      reconnectTimer = setTimeout(connect, delayMs);
    };
  };

  connect();

  return () => {
    closedByClient = true;
    clearTimers();
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
      socket.close();
    }
  };
}

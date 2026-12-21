import { apiRequest } from "./apiClient";

const STORAGE_KEY = "rescue_offline_queue_v1";

function generateIdempotencyKey() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `OFF-${crypto.randomUUID()}`;
  }
  return `OFF-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

export function loadLocalQueue() {
  if (typeof localStorage === "undefined") return [];
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveLocalQueue(items) {
  if (typeof localStorage === "undefined") return;
  localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
}

export function enqueueOfflineMessage({ message_type = "SOS_STATUS", subject, body }) {
  const queue = loadLocalQueue();
  const entry = {
    client_message_id: generateIdempotencyKey(),
    message_type,
    subject: subject.trim(),
    body: body.trim(),
    status: "PENDING",
    retry_count: 0,
    queued_at: new Date().toISOString(),
    delivered_at: null,
    duplicate: false,
    last_error: null,
  };
  const updated = [entry, ...queue];
  saveLocalQueue(updated);
  return updated;
}

export function clearDeliveredFromLocalQueue() {
  const remaining = loadLocalQueue().filter((item) => item.status !== "DELIVERED");
  saveLocalQueue(remaining);
  return remaining;
}

export async function syncLocalQueue(isNetworkOffline = false) {
  const queue = loadLocalQueue();
  if (isNetworkOffline) {
    return { queue, synced: 0, failed: 0, duplicates: 0, skippedOffline: true };
  }

  let synced = 0;
  let failed = 0;
  let duplicates = 0;
  const nextQueue = [];

  for (const item of queue) {
    if (item.status === "DELIVERED") {
      nextQueue.push(item);
      continue;
    }
    try {
      const res = await apiRequest("/api/v1/offline-sim/sync", {
        method: "POST",
        body: {
          client_message_id: item.client_message_id,
          message_type: item.message_type,
          subject: item.subject,
          body: item.body,
          retry_count: item.retry_count + 1,
          queued_at: item.queued_at,
        },
      });
      if (res?.duplicate) duplicates += 1;
      else synced += 1;
      nextQueue.push({
        ...item,
        status: "DELIVERED",
        retry_count: item.retry_count + 1,
        delivered_at: res?.delivered_at || new Date().toISOString(),
        duplicate: Boolean(res?.duplicate),
        last_error: null,
      });
    } catch (err) {
      failed += 1;
      nextQueue.push({
        ...item,
        status: "FAILED",
        retry_count: item.retry_count + 1,
        last_error: err?.message || "Sync failed",
      });
    }
  }

  saveLocalQueue(nextQueue);
  return { queue: nextQueue, synced, failed, duplicates, skippedOffline: false };
}

export async function fetchSyncedServerMessages() {
  return apiRequest("/api/v1/offline-sim/messages");
}

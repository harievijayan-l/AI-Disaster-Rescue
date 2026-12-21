import { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck, Wifi, WifiOff } from "lucide-react";
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  openNotificationSocket,
} from "../../services/notificationService";

export function NotificationCenter() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [wsStatus, setWsStatus] = useState("connecting");
  const [loading, setLoading] = useState(false);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    try {
      const list = await fetchNotifications(false);
      setItems(Array.isArray(list) ? list : []);
    } catch {
      // Leave current list untouched if network temporarily unavailable
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadNotifications();
    const disconnect = openNotificationSocket({
      onNotification: (notif) => {
        setItems((prev) => {
          if (prev.some((p) => p.id === notif.id)) return prev;
          return [notif, ...prev];
        });
      },
      onStatusChange: (st) => setWsStatus(st),
    });
    return disconnect;
  }, [loadNotifications]);

  const unreadCount = items.filter((n) => !n.is_read).length;

  const handleMarkRead = async (id) => {
    try {
      await markNotificationRead(id);
      setItems((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true, read_at: new Date().toISOString() } : n))
      );
    } catch {
      // Ignore transient failure
    }
  };

  const handleMarkAll = async () => {
    try {
      await markAllNotificationsRead();
      const now = new Date().toISOString();
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true, read_at: n.read_at || now })));
    } catch {
      // Ignore transient failure
    }
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) loadNotifications();
        }}
        aria-label="Open notifications"
        className="relative inline-flex items-center justify-center rounded-lg border border-slate-700 bg-slate-900 p-2 text-slate-200 transition hover:border-sky-500/40 hover:text-white"
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        {unreadCount > 0 && (
          <span className="absolute -right-1.5 -top-1.5 inline-flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-2xl border border-slate-700 bg-slate-900/95 text-xs shadow-2xl backdrop-blur-xl sm:w-96">
          <div className="flex items-center justify-between border-b border-slate-800 px-3.5 py-2.5">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-white">Notifications</span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] ${
                  wsStatus === "connected"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                {wsStatus === "connected" ? (
                  <Wifi className="h-2.5 w-2.5" aria-hidden="true" />
                ) : (
                  <WifiOff className="h-2.5 w-2.5" aria-hidden="true" />
                )}
                {wsStatus}
              </span>
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={handleMarkAll}
                className="inline-flex items-center gap-1 text-[11px] font-medium text-sky-300 hover:text-sky-200"
              >
                <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-slate-800/70">
            {loading && items.length === 0 ? (
              <p className="p-4 text-center text-slate-400">Loading notifications...</p>
            ) : items.length === 0 ? (
              <p className="p-4 text-center text-slate-400">No notifications yet.</p>
            ) : (
              items.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => !n.is_read && handleMarkRead(n.id)}
                  className={`block w-full px-3.5 py-2.5 text-left transition hover:bg-slate-800/60 ${
                    n.is_read ? "opacity-70" : "bg-sky-500/5"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-semibold text-white">{n.title}</p>
                    {!n.is_read && <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-sky-400" />}
                  </div>
                  <p className="mt-0.5 text-[11px] text-slate-300">{n.message}</p>
                  <p className="mt-1 text-[10px] text-slate-500">
                    {n.notification_type} ·{" "}
                    {n.created_at ? new Date(n.created_at).toLocaleString() : "Just now"}
                  </p>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

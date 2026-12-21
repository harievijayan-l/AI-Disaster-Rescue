import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, CloudOff, RefreshCw, Send, Trash2, Wifi } from "lucide-react";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { StatusBadge } from "../components/StatusBadge";
import {
  clearDeliveredFromLocalQueue,
  enqueueOfflineMessage,
  fetchSyncedServerMessages,
  loadLocalQueue,
  syncLocalQueue,
} from "../services/offlineQueueService";

function statusTone(status) {
  if (status === "DELIVERED") return "success";
  if (status === "FAILED") return "error";
  return "warning";
}

export function OfflineCommSimPage() {
  const [simulatedOffline, setSimulatedOffline] = useState(false);
  const [queue, setQueue] = useState(() => loadLocalQueue());
  const [serverHistory, setServerHistory] = useState([]);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [messageType, setMessageType] = useState("SOS_STATUS");
  const [syncing, setSyncing] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const loadServerHistory = useCallback(async () => {
    if (simulatedOffline) return;
    try {
      const rows = await fetchSyncedServerMessages();
      setServerHistory(Array.isArray(rows) ? rows : []);
    } catch {
      // Ignore while offline
    }
  }, [simulatedOffline]);

  useEffect(() => {
    loadServerHistory();
  }, [loadServerHistory]);

  const handleFlush = useCallback(
    async (offlineFlag = simulatedOffline) => {
      if (offlineFlag) {
        setNotice("Network is simulated offline — queued messages remain safely stored locally.");
        return;
      }
      setSyncing(true);
      setError("");
      try {
        const res = await syncLocalQueue(false);
        setQueue(res.queue);
        setNotice(
          `Sync complete: ${res.synced} delivered, ${res.duplicates} duplicate(s) skipped, ${res.failed} failed.`
        );
        await loadServerHistory();
      } catch (err) {
        setError(err?.message || "Queue sync failed.");
      } finally {
        setSyncing(false);
      }
    },
    [simulatedOffline, loadServerHistory]
  );

  const handleToggleNetwork = async () => {
    const nextOffline = !simulatedOffline;
    setSimulatedOffline(nextOffline);
    if (!nextOffline) {
      await handleFlush(false);
    } else {
      setNotice("Simulated network outage enabled. New messages will be persisted locally.");
    }
  };

  const handleQueueSubmit = async (evt) => {
    evt.preventDefault();
    setError("");
    setNotice("");
    if (subject.trim().length < 2 || body.trim().length < 2) {
      setError("Please enter both a subject and message body (at least 2 characters).");
      return;
    }
    const updated = enqueueOfflineMessage({ message_type: messageType, subject, body });
    setQueue(updated);
    setSubject("");
    setBody("");
    if (simulatedOffline) {
      setNotice("Message queued locally in persistent browser storage (PENDING delivery).");
    } else {
      await handleFlush(false);
    }
  };

  const counts = {
    pending: queue.filter((m) => m.status === "PENDING").length,
    delivered: queue.filter((m) => m.status === "DELIVERED").length,
    failed: queue.filter((m) => m.status === "FAILED").length,
  };

  return (
    <AuthenticatedShell
      title="Offline Communication Simulation"
      subtitle="Software-level persistent store-and-forward queue with retry tracking and idempotent deduplication."
    >
      <div className="space-y-4">
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/35 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            <strong>Simulation Notice:</strong> This module is a software-level offline queue
            simulation using browser persistent storage and backend idempotency keys. No physical
            LoRa or ESP32 hardware radio link is attached or claimed.
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={handleToggleNetwork}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 font-semibold transition ${
                simulatedOffline
                  ? "bg-rose-500/20 text-rose-200 ring-1 ring-rose-500/50"
                  : "bg-emerald-500/20 text-emerald-200 ring-1 ring-emerald-500/50"
              }`}
            >
              {simulatedOffline ? (
                <>
                  <CloudOff className="h-4 w-4" aria-hidden="true" />
                  Simulated: OFFLINE (Click to Reconnect)
                </>
              ) : (
                <>
                  <Wifi className="h-4 w-4" aria-hidden="true" />
                  Simulated: ONLINE (Click to Drop Link)
                </>
              )}
            </button>
            <span className="text-slate-300">
              Pending: <strong>{counts.pending}</strong> · Delivered:{" "}
              <strong>{counts.delivered}</strong> · Failed: <strong>{counts.failed}</strong>
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => handleFlush(simulatedOffline)}
              disabled={syncing || simulatedOffline}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} aria-hidden="true" />
              Retry Sync
            </button>
            <button
              type="button"
              onClick={() => setQueue(clearDeliveredFromLocalQueue())}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-300 hover:bg-slate-800"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Clear Delivered
            </button>
          </div>
        </div>

        {notice && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{notice}</span>
          </div>
        )}
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
            {error}
          </div>
        )}

        <form
          onSubmit={handleQueueSubmit}
          className="grid gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs sm:grid-cols-4"
        >
          <select
            value={messageType}
            onChange={(e) => setMessageType(e.target.value)}
            aria-label="Message type"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
          >
            <option value="SOS_STATUS">SOS Status Update</option>
            <option value="FIELD_REPORT">Field Condition Report</option>
            <option value="RESOURCE_REQUEST">Supply / Resource Need</option>
          </select>
          <input
            required
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="Message subject..."
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 sm:col-span-2"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 font-semibold text-slate-950 hover:bg-sky-400"
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            {simulatedOffline ? "Queue Locally" : "Send & Persist"}
          </button>
          <textarea
            required
            rows={2}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder="Enter field message content (persists locally when offline)..."
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 sm:col-span-4"
          />
        </form>

        <section className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs">
          <h2 className="mb-3 text-sm font-semibold text-white">
            Local Persistent Queue ({queue.length})
          </h2>
          {queue.length === 0 ? (
            <p className="text-slate-400">No messages currently stored in the local queue.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[700px] text-left">
                <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Idempotency Key</th>
                    <th className="py-2 pr-3">Subject</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Retries</th>
                    <th className="py-2 pr-3">Queued</th>
                    <th className="py-2">Delivered</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {queue.map((m) => (
                    <tr key={m.client_message_id} className="text-slate-200">
                      <td className="py-2 pr-3 font-mono text-[10px] text-sky-400">
                        {m.client_message_id}
                      </td>
                      <td className="py-2 pr-3">
                        <p className="font-medium text-white">{m.subject}</p>
                        <p className="truncate text-[11px] text-slate-400">{m.body}</p>
                      </td>
                      <td className="py-2 pr-3">
                        <StatusBadge
                          tone={statusTone(m.status)}
                          label={m.duplicate ? "DEDUPED" : m.status}
                        />
                      </td>
                      <td className="py-2 pr-3">{m.retry_count}</td>
                      <td className="py-2 pr-3 text-slate-400">
                        {new Date(m.queued_at).toLocaleTimeString()}
                      </td>
                      <td className="py-2 text-slate-400">
                        {m.delivered_at ? new Date(m.delivered_at).toLocaleTimeString() : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs">
          <h2 className="mb-2 text-sm font-semibold text-white">
            Server-Delivered History ({serverHistory.length})
          </h2>
          {serverHistory.length === 0 ? (
            <p className="text-slate-400">No messages synced to the backend database yet.</p>
          ) : (
            <ul className="space-y-1.5">
              {serverHistory.map((row) => (
                <li
                  key={row.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2"
                >
                  <div>
                    <p className="font-medium text-white">{row.subject}</p>
                    <p className="text-[11px] text-slate-400">
                      {row.message_type} · Key: {row.client_message_id} · Retries: {row.retry_count}
                    </p>
                  </div>
                  <span className="text-[11px] text-emerald-300">
                    {row.delivered_at ? new Date(row.delivered_at).toLocaleString() : "DELIVERED"}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </AuthenticatedShell>
  );
}

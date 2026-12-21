import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BarChart2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Edit3,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { PriorityBadge } from "./PriorityBadge";
import {
  fetchPrioritizedRequests,
  fetchPriorityBenchmark,
  overrideSosPriority,
} from "../../services/priorityService";

const CATEGORIES = ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"];

const FACTOR_LABELS = [
  ["emergency_category", "Category"],
  ["predicted_severity", "Severity / AI"],
  ["people_affected", "People Affected"],
  ["medical_assistance", "Medical Need"],
  ["life_threatening_conditions", "Life Threat"],
  ["waiting_time", "Wait Time"],
  ["location_and_hazard", "Location / Hazard"],
];

export function PriorityQueuePanel() {
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [fallbackOnly, setFallbackOnly] = useState(false);
  const [overrideOnly, setOverrideOnly] = useState(false);
  const [expandedId, setExpandedId] = useState(null);

  const [overrideTarget, setOverrideTarget] = useState(null);
  const [overrideCategory, setOverrideCategory] = useState("CRITICAL");
  const [overrideScore, setOverrideScore] = useState("");
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideError, setOverrideError] = useState("");
  const [overrideSaving, setOverrideSaving] = useState(false);

  const [benchmark, setBenchmark] = useState(null);
  const [showBenchmark, setShowBenchmark] = useState(false);
  const [benchmarkError, setBenchmarkError] = useState("");

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const items = await fetchPrioritizedRequests({
        category: categoryFilter,
        q: searchQuery,
        usedFallback: fallbackOnly,
        isOverride: overrideOnly,
      });
      setRequests(Array.isArray(items) ? items : []);
    } catch (err) {
      setError(err?.message || "Failed to load prioritized SOS queue.");
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, searchQuery, fallbackOnly, overrideOnly]);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  const handleToggleBenchmark = async () => {
    const next = !showBenchmark;
    setShowBenchmark(next);
    if (next && !benchmark) {
      setBenchmarkError("");
      try {
        const res = await fetchPriorityBenchmark();
        setBenchmark(res);
      } catch (err) {
        setBenchmarkError(err?.message || "Failed to load FIFO comparison benchmark.");
      }
    }
  };

  const openOverride = (item) => {
    setOverrideTarget(item);
    setOverrideCategory(item.priority_category);
    setOverrideScore(String(item.priority_score));
    setOverrideReason("");
    setOverrideError("");
  };

  const handleSubmitOverride = async (evt) => {
    evt.preventDefault();
    if (!overrideTarget) return;
    const cleaned = overrideReason.trim();
    if (cleaned.length < 5) {
      setOverrideError("Mandatory reason must be at least 5 characters.");
      return;
    }
    setOverrideSaving(true);
    setOverrideError("");
    try {
      await overrideSosPriority(overrideTarget.sos_id, {
        priority_category: overrideCategory,
        priority_score: overrideScore === "" ? null : Number(overrideScore),
        reason: cleaned,
      });
      setOverrideTarget(null);
      await loadQueue();
    } catch (err) {
      setOverrideError(err?.message || "Failed to save priority override.");
    } finally {
      setOverrideSaving(false);
    }
  };

  return (
    <section className="space-y-4 rounded-xl border border-slate-800 glass-panel p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-white">
            AI-Assisted Emergency Prioritization Queue
          </h2>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
            <ShieldCheck className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
            Sorted Critical → High → Medium → Low. Model scores are uncalibrated estimates; officer verification is mandatory before dispatch.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleToggleBenchmark}
            className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/10 px-3 py-1.5 text-xs font-medium text-sky-300 hover:bg-sky-500/20"
          >
            <BarChart2 className="h-3.5 w-3.5" aria-hidden="true" />
            {showBenchmark ? "Hide FIFO Benchmark" : "Compare vs FIFO"}
          </button>
          <button
            type="button"
            onClick={loadQueue}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh Queue
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex flex-wrap gap-1">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                categoryFilter === cat
                  ? "border-sky-400 bg-sky-500/20 text-white"
                  : "border-slate-700 bg-slate-900/70 text-slate-300 hover:bg-slate-800"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="relative min-w-[200px] flex-1">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Filter by code, category, or description..."
            aria-label="Filter prioritized SOS requests"
            className="w-full rounded-lg border border-slate-700 bg-slate-950/70 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/60 px-2.5 py-1.5 text-xs text-slate-300">
          <input
            type="checkbox"
            checked={fallbackOnly}
            onChange={(e) => setFallbackOnly(e.target.checked)}
            className="accent-amber-400"
          />
          Fallback only
        </label>

        <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/60 px-2.5 py-1.5 text-xs text-slate-300">
          <input
            type="checkbox"
            checked={overrideOnly}
            onChange={(e) => setOverrideOnly(e.target.checked)}
            className="accent-sky-400"
          />
          Overrides only
        </label>
      </div>

      {/* FIFO vs Proposed Comparison */}
      {showBenchmark && (
        <div className="rounded-xl border border-slate-700 bg-slate-950/70 p-4 text-xs">
          <h3 className="font-semibold text-white">FIFO vs Proposed Explainable Prioritization</h3>
          {benchmarkError ? (
            <p className="mt-2 text-rose-300">{benchmarkError}</p>
          ) : !benchmark ? (
            <p className="mt-2 text-slate-400">Computing live comparison benchmark...</p>
          ) : (
            <div className="mt-3 space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3">
                  <div className="font-semibold text-slate-300">{benchmark.fifo_metrics.strategy}</div>
                  <div className="mt-1 text-slate-400">
                    Avg Critical Rank: <span className="text-white">{benchmark.fifo_metrics.avg_critical_rank}</span> ·
                    Critical in Top-3: <span className="text-white">{benchmark.fifo_metrics.critical_in_top_3}</span> ·
                    Medical in Top-3: <span className="text-white">{benchmark.fifo_metrics.medical_in_top_3}</span>
                  </div>
                </div>
                <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3">
                  <div className="font-semibold text-emerald-200">{benchmark.proposed_metrics.strategy}</div>
                  <div className="mt-1 text-emerald-100/80">
                    Avg Critical Rank: <span className="text-white">{benchmark.proposed_metrics.avg_critical_rank}</span> ·
                    Critical in Top-3: <span className="text-white">{benchmark.proposed_metrics.critical_in_top_3}</span> ·
                    Medical in Top-3: <span className="text-white">{benchmark.proposed_metrics.medical_in_top_3}</span>
                  </div>
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-[11px]">
                  <thead className="border-b border-slate-800 text-slate-400">
                    <tr>
                      <th className="py-1.5 pr-3">Scenario</th>
                      <th className="py-1.5 pr-3">Priority</th>
                      <th className="py-1.5 pr-3">Score</th>
                      <th className="py-1.5 pr-3">Wait (m)</th>
                      <th className="py-1.5 pr-3">FIFO Rank</th>
                      <th className="py-1.5 pr-3">Proposed Rank</th>
                      <th className="py-1.5">Delta</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {benchmark.scenarios.map((row) => (
                      <tr key={row.scenario_id}>
                        <td className="py-1.5 pr-3 text-slate-200">{row.scenario_id}: {row.label}</td>
                        <td className="py-1.5 pr-3"><PriorityBadge category={row.priority_category} /></td>
                        <td className="py-1.5 pr-3 font-mono text-white">{row.priority_score}</td>
                        <td className="py-1.5 pr-3 text-slate-400">{row.waiting_time_minutes}</td>
                        <td className="py-1.5 pr-3 text-slate-400">#{row.fifo_rank}</td>
                        <td className="py-1.5 pr-3 font-semibold text-sky-300">#{row.proposed_rank}</td>
                        <td className={`py-1.5 font-mono ${row.rank_delta > 0 ? "text-emerald-300" : row.rank_delta < 0 ? "text-amber-300" : "text-slate-400"}`}>
                          {row.rank_delta > 0 ? `+${row.rank_delta}` : row.rank_delta}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
          {error}
        </div>
      )}

      {loading ? (
        <div role="status" className="rounded-lg border border-slate-800 bg-slate-950/40 p-8 text-center text-xs text-slate-400">
          Loading prioritized emergency queue...
        </div>
      ) : requests.length === 0 ? (
        <div className="rounded-lg border border-slate-800 bg-slate-950/40 p-8 text-center text-xs text-slate-400">
          No SOS requests match the active priority filters.
        </div>
      ) : (
        <div className="space-y-3">
          {requests.map((item) => {
            const isExpanded = expandedId === item.sos_id;
            return (
              <div
                key={item.sos_id}
                className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 transition hover:border-slate-700"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <PriorityBadge category={item.priority_category} />
                      <span className="font-mono text-xs font-semibold text-white">
                        {item.request_code}
                      </span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-sky-300">
                        Score: {item.priority_score}/100
                      </span>
                      {item.ai_prediction?.used_fallback ? (
                        <span className="inline-flex items-center gap-1 rounded border border-amber-500/40 bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-300">
                          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                          Fallback Rules
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded border border-sky-500/40 bg-sky-500/10 px-1.5 py-0.5 text-[10px] font-medium text-sky-300">
                          <Cpu className="h-3 w-3" aria-hidden="true" />
                          AI: {item.ai_prediction?.predicted_severity_level}
                        </span>
                      )}
                      {item.is_override && (
                        <span className="rounded border border-purple-500/40 bg-purple-500/10 px-1.5 py-0.5 text-[10px] font-medium text-purple-300">
                          Officer Override
                        </span>
                      )}
                    </div>
                    <div className="text-sm font-medium text-slate-100">{item.emergency_type}</div>
                    <p className="text-xs text-slate-400">
                      {item.location_name || "Location pending"}
                      {item.city ? `, ${item.city}` : ""} · {item.people_count} affected ·
                      Waiting {Math.round(item.waiting_time_minutes)} min · Status: {item.status}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => openOverride(item)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                    >
                      <Edit3 className="h-3 w-3" aria-hidden="true" />
                      Override
                    </button>
                    <button
                      type="button"
                      onClick={() => setExpandedId(isExpanded ? null : item.sos_id)}
                      aria-expanded={isExpanded}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                    >
                      {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                      {isExpanded ? "Hide Reasons" : "Why?"}
                    </button>
                  </div>
                </div>

                {isExpanded && (
                  <div className="mt-3 space-y-3 border-t border-slate-800 pt-3 text-xs">
                    <div className="grid gap-2 sm:grid-cols-4 lg:grid-cols-7">
                      {FACTOR_LABELS.map(([key, label]) => (
                        <div key={key} className="rounded border border-slate-800 bg-slate-900/70 px-2 py-1.5">
                          <div className="text-[10px] text-slate-400">{label}</div>
                          <div className="font-mono text-xs font-semibold text-white">
                            +{item.factor_breakdown?.[key] ?? 0}
                          </div>
                        </div>
                      ))}
                    </div>

                    <div>
                      <div className="font-semibold text-slate-200">Reasons for Priority</div>
                      <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-300">
                        {(item.reasons || []).map((r, i) => (
                          <li key={i}>{r}</li>
                        ))}
                      </ul>
                    </div>

                    <div className="rounded-lg border border-sky-500/20 bg-sky-500/5 px-3 py-2 text-sky-200">
                      <span className="font-semibold">Recommended Action:</span> {item.recommended_action}
                    </div>

                    <div className="text-[11px] text-slate-400">
                      {item.ai_prediction?.score_calibration_notice}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Officer Override Modal */}
      {overrideTarget && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Override priority for ${overrideTarget.request_code}`}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4"
        >
          <form
            onSubmit={handleSubmitOverride}
            className="w-full max-w-md space-y-4 rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl"
          >
            <div>
              <h3 className="text-base font-semibold text-white">
                Override Priority — {overrideTarget.request_code}
              </h3>
              <p className="mt-1 text-xs text-slate-400">
                A mandatory audit reason is logged and linked to your officer account.
              </p>
            </div>

            {overrideError && (
              <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                {overrideError}
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs text-slate-300">
                Priority Category
                <select
                  value={overrideCategory}
                  onChange={(e) => setOverrideCategory(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                >
                  {["CRITICAL", "HIGH", "MEDIUM", "LOW"].map((cat) => (
                    <option key={cat} value={cat}>{cat}</option>
                  ))}
                </select>
              </label>
              <label className="block text-xs text-slate-300">
                Score Override (0–100, optional)
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={overrideScore}
                  onChange={(e) => setOverrideScore(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                />
              </label>
            </div>

            <label className="block text-xs text-slate-300">
              Mandatory Override Reason
              <textarea
                rows={3}
                value={overrideReason}
                onChange={(e) => setOverrideReason(e.target.value)}
                placeholder="Explain operational justification (min 5 characters)..."
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
              />
            </label>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setOverrideTarget(null)}
                className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={overrideSaving}
                className="rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-60"
              >
                {overrideSaving ? "Saving..." : "Save Override"}
              </button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}

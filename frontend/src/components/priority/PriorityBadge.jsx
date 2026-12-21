const CATEGORY_STYLES = {
  CRITICAL: "border-rose-500/50 bg-rose-500/15 text-rose-300",
  HIGH: "border-amber-500/50 bg-amber-500/15 text-amber-300",
  MEDIUM: "border-sky-500/50 bg-sky-500/15 text-sky-300",
  LOW: "border-emerald-500/50 bg-emerald-500/15 text-emerald-300",
};

export function PriorityBadge({ category }) {
  const key = String(category || "LOW").toUpperCase();
  const cls = CATEGORY_STYLES[key] || CATEGORY_STYLES.LOW;
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold tracking-wide ${cls}`}
    >
      {key}
    </span>
  );
}

const TONE_CLASSES = {
  success: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  error: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  neutral: "border-slate-700 bg-slate-800/80 text-slate-300",
  info: "border-sky-500/40 bg-sky-500/10 text-sky-300",
  critical: "border-rose-500/50 bg-rose-500/15 text-rose-300",
  high: "border-orange-500/40 bg-orange-500/10 text-orange-300",
  moderate: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  low: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
};

const DOT_CLASSES = {
  success: "bg-emerald-400",
  warning: "bg-amber-400",
  error: "bg-rose-400",
  neutral: "bg-slate-400",
  info: "bg-sky-400",
  critical: "bg-rose-400",
  high: "bg-orange-400",
  moderate: "bg-amber-400",
  low: "bg-emerald-400",
};

export function mapSeverityToTone(severity) {
  switch ((severity || "").toLowerCase()) {
    case "critical":
    case "life-threatening":
      return "critical";
    case "high":
    case "urgent":
      return "high";
    case "moderate":
    case "standard":
      return "moderate";
    case "low":
      return "low";
    default:
      return "neutral";
  }
}

export function mapOperationalStatusToTone(status) {
  switch ((status || "").toLowerCase()) {
    case "active":
    case "pending":
      return "critical";
    case "acknowledged":
    case "standby":
    case "monitoring":
      return "warning";
    case "dispatched":
    case "deployed":
    case "contained":
      return "info";
    case "available":
    case "resolved":
      return "success";
    case "maintenance":
      return "neutral";
    default:
      return "neutral";
  }
}

export function StatusBadge({ tone = "neutral", label, pulse = false }) {
  const pillStyle = TONE_CLASSES[tone] || TONE_CLASSES.neutral;
  const dotStyle = DOT_CLASSES[tone] || DOT_CLASSES.neutral;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide whitespace-nowrap ${pillStyle}`}
    >
      <span className="relative flex h-2 w-2">
        {pulse && (
          <span
            className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-75 ${dotStyle}`}
          />
        )}
        <span className={`relative inline-flex h-2 w-2 rounded-full ${dotStyle}`} />
      </span>
      {label}
    </span>
  );
}

const ACCENT_MAP = {
  rose: {
    icon: "border-rose-500/35 bg-rose-500/15 text-rose-400",
    bar: "from-rose-500/80 via-rose-400/50 to-transparent",
    stroke: "#fb7185",
  },
  amber: {
    icon: "border-amber-500/35 bg-amber-500/15 text-amber-400",
    bar: "from-amber-500/80 via-amber-400/50 to-transparent",
    stroke: "#fbbf24",
  },
  sky: {
    icon: "border-sky-500/35 bg-sky-500/15 text-sky-400",
    bar: "from-sky-500/80 via-sky-400/50 to-transparent",
    stroke: "#38bdf8",
  },
  emerald: {
    icon: "border-emerald-500/35 bg-emerald-500/15 text-emerald-400",
    bar: "from-emerald-500/80 via-emerald-400/50 to-transparent",
    stroke: "#34d399",
  },
};

export function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = "sky",
  badgeText,
  sparkline,
  onClick,
}) {
  const palette = ACCENT_MAP[accent] || ACCENT_MAP.sky;
  const Wrapper = onClick ? "button" : "article";

  const sparkPath =
    Array.isArray(sparkline) && sparkline.length > 1
      ? (() => {
          const min = Math.min(...sparkline);
          const max = Math.max(...sparkline);
          const span = Math.max(1, max - min);
          return sparkline
            .map((val, idx) => {
              const x = (idx / (sparkline.length - 1)) * 76;
              const y = 22 - ((val - min) / span) * 18;
              return `${idx === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
            })
            .join(" ");
        })()
      : null;

  return (
    <Wrapper
      type={onClick ? "button" : undefined}
      onClick={onClick}
      className={`group relative overflow-hidden rounded-xl border border-slate-800/90 glass-panel p-5 text-left shadow-lg shadow-slate-950/50 transition duration-200 hover:border-slate-700 ${
        onClick ? "w-full cursor-pointer hover:-translate-y-0.5" : ""
      }`}
    >
      <div className={`absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r ${palette.bar}`} />

      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            {title}
          </p>
          <p className="mt-2 font-mono text-2xl font-bold tracking-tight text-white">
            {value}
          </p>
        </div>
        {Icon && (
          <div className={`rounded-lg border p-2.5 transition group-hover:scale-105 ${palette.icon}`}>
            <Icon className="h-5 w-5" aria-hidden="true" />
          </div>
        )}
      </div>

      <div className="mt-3 flex items-end justify-between gap-2">
        <span className="text-xs leading-snug text-slate-400">{subtitle}</span>
        {sparkPath ? (
          <svg
            viewBox="0 0 76 24"
            className="h-6 w-20 shrink-0 overflow-visible"
            aria-hidden="true"
          >
            <path
              d={sparkPath}
              fill="none"
              stroke={palette.stroke}
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        ) : (
          badgeText && (
            <span className="rounded-md border border-slate-700/80 bg-slate-950/70 px-2 py-0.5 font-mono text-[10px] text-slate-300">
              {badgeText}
            </span>
          )
        )}
      </div>
    </Wrapper>
  );
}

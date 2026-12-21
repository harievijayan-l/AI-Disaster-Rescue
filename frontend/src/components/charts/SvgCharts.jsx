import { useState } from "react";

export function AreaTrendChart({ title, subtitle, data }) {
  const [hoveredIdx, setHoveredIdx] = useState(null);
  const width = 560;
  const height = 220;
  const padX = 36;
  const padY = 24;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;
  const maxVal = Math.max(1, ...data.flatMap((d) => [d.reported, d.resolved])) * 1.15;

  const getPoint = (idx, val) => {
    const x = data.length === 1 ? padX + innerW / 2 : padX + (idx / (data.length - 1)) * innerW;
    const y = padY + innerH - (val / maxVal) * innerH;
    return { x, y };
  };

  const reportedPoints = data.map((d, i) => getPoint(i, d.reported));
  const resolvedPoints = data.map((d, i) => getPoint(i, d.resolved));

  const toLinePath = (pts) =>
    pts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");

  const toAreaPath = (pts) => {
    if (pts.length === 0) return "";
    const base = padY + innerH;
    return `${toLinePath(pts)} L ${pts[pts.length - 1].x.toFixed(1)} ${base} L ${pts[0].x.toFixed(1)} ${base} Z`;
  };

  const activePoint = hoveredIdx != null ? data[hoveredIdx] : null;

  return (
    <article className="relative rounded-xl border border-slate-800/90 glass-panel p-5 shadow-lg shadow-slate-950/40">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-white">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
        </div>
        <div className="flex items-center gap-4 text-xs text-slate-300">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-400 shadow-[0_0_8px_#fb7185]" />{" "}
            Reported
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />{" "}
            Resolved
          </span>
        </div>
      </div>

      <div className="relative mt-4">
        {activePoint && (
          <div className="pointer-events-none absolute top-0 right-2 z-10 rounded-lg border border-sky-500/35 bg-slate-950/95 px-3 py-2 text-xs shadow-xl animate-slide-up">
            <p className="font-mono font-semibold text-sky-300">{activePoint.day}</p>
            <p className="mt-0.5 text-rose-300">Reported: {activePoint.reported}</p>
            <p className="text-emerald-300">Resolved: {activePoint.resolved}</p>
          </div>
        )}

        <svg viewBox={`0 0 ${width} ${height}`} className="h-52 w-full overflow-visible">
          <defs>
            <linearGradient id="reportedFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#fb7185" stopOpacity="0.32" />
              <stop offset="100%" stopColor="#fb7185" stopOpacity="0.02" />
            </linearGradient>
            <linearGradient id="resolvedFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#34d399" stopOpacity="0.28" />
              <stop offset="100%" stopColor="#34d399" stopOpacity="0.02" />
            </linearGradient>
          </defs>

          {[0.25, 0.5, 0.75, 1].map((ratio) => {
            const y = padY + innerH * (1 - ratio);
            return (
              <g key={ratio}>
                <line
                  x1={padX}
                  y1={y}
                  x2={width - padX}
                  y2={y}
                  stroke="#1e293b"
                  strokeDasharray="4 4"
                />
                <text
                  x={padX - 8}
                  y={y + 4}
                  textAnchor="end"
                  className="fill-slate-500 font-mono text-[10px]"
                >
                  {Math.round(maxVal * ratio)}
                </text>
              </g>
            );
          })}

          <path d={toAreaPath(reportedPoints)} fill="url(#reportedFill)" />
          <path d={toAreaPath(resolvedPoints)} fill="url(#resolvedFill)" />

          <path
            d={toLinePath(reportedPoints)}
            fill="none"
            stroke="#fb7185"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          <path
            d={toLinePath(resolvedPoints)}
            fill="none"
            stroke="#34d399"
            strokeWidth="2.5"
            strokeLinecap="round"
          />

          {data.map((d, idx) => {
            const rp = reportedPoints[idx];
            const rs = resolvedPoints[idx];
            const isHovered = hoveredIdx === idx;
            return (
              <g
                key={d.day}
                onMouseEnter={() => setHoveredIdx(idx)}
                onMouseLeave={() => setHoveredIdx(null)}
                className="cursor-pointer"
              >
                <rect x={rp.x - 22} y={padY} width="44" height={innerH} fill="transparent" />
                {isHovered && (
                  <line
                    x1={rp.x}
                    y1={padY}
                    x2={rp.x}
                    y2={padY + innerH}
                    stroke="#38bdf8"
                    strokeOpacity="0.6"
                    strokeDasharray="3 3"
                  />
                )}
                <circle
                  cx={rp.x}
                  cy={rp.y}
                  r={isHovered ? 5.5 : 3.5}
                  className="fill-rose-400 stroke-slate-950 transition-all"
                  strokeWidth="1.5"
                />
                <circle
                  cx={rs.x}
                  cy={rs.y}
                  r={isHovered ? 5.5 : 3.5}
                  className="fill-emerald-400 stroke-slate-950 transition-all"
                  strokeWidth="1.5"
                />
                <text
                  x={rp.x}
                  y={height - 4}
                  textAnchor="middle"
                  className={`font-mono text-[10px] ${isHovered ? "fill-sky-300 font-semibold" : "fill-slate-400"}`}
                >
                  {d.day}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </article>
  );
}

export function HorizontalBarChart({ title, subtitle, items, valueUnit = "" }) {
  const maxVal = Math.max(1, ...items.map((item) => item.value));

  return (
    <article className="rounded-xl border border-slate-800/90 glass-panel p-5 shadow-lg shadow-slate-950/40">
      <h3 className="text-sm font-semibold text-white">{title}</h3>
      {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}

      <div className="mt-4 space-y-3.5">
        {items.map((item) => {
          const pct = Math.max(4, Math.round((item.value / maxVal) * 100));
          return (
            <div key={item.label} className="group">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-slate-200 group-hover:text-white">
                  {item.label}
                </span>
                <span className="font-mono text-slate-400">
                  {item.value}
                  {valueUnit}
                  {item.meta ? ` · ${item.meta}` : ""}
                </span>
              </div>
              <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-slate-800/90">
                <div
                  className={`h-full rounded-full transition-all duration-300 group-hover:brightness-110 ${
                    item.barClass || "bg-sky-400"
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </article>
  );
}

export function DonutBreakdownChart({ title, subtitle, segments }) {
  const [hoveredSeg, setHoveredSeg] = useState(null);
  const rawTotal = segments.reduce((sum, seg) => sum + seg.value, 0);
  const total = Math.max(1, rawTotal);
  const radius = 52;
  const circumference = 2 * Math.PI * radius;

  let cumulativePct = 0;

  return (
    <article className="rounded-xl border border-slate-800/90 glass-panel p-5 shadow-lg shadow-slate-950/40">
      <h3 className="text-sm font-semibold text-white">{title}</h3>
      {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}

      <div className="mt-5 flex flex-col items-center gap-6 sm:flex-row">
        <div className="relative h-36 w-36 shrink-0">
          <svg viewBox="0 0 140 140" className="h-full w-full -rotate-90">
            <circle
              cx="70"
              cy="70"
              r={radius}
              fill="transparent"
              stroke="#1e293b"
              strokeWidth="16"
            />
            {segments.map((seg) => {
              const pct = seg.value / total;
              const dashLength = pct * circumference;
              const dashOffset = -cumulativePct * circumference;
              cumulativePct += pct;
              const isHovered = hoveredSeg?.label === seg.label;
              return (
                <circle
                  key={seg.label}
                  cx="70"
                  cy="70"
                  r={radius}
                  fill="transparent"
                  stroke={seg.color}
                  strokeWidth={isHovered ? "19" : "16"}
                  strokeDasharray={`${dashLength} ${circumference}`}
                  strokeDashoffset={dashOffset}
                  className="cursor-pointer transition-all duration-200"
                  onMouseEnter={() => setHoveredSeg(seg)}
                  onMouseLeave={() => setHoveredSeg(null)}
                />
              );
            })}
          </svg>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className="font-mono text-xl font-bold text-white">
              {hoveredSeg ? hoveredSeg.value : rawTotal}
            </span>
            <span className="text-[10px] uppercase tracking-wider text-slate-400">
              {hoveredSeg ? hoveredSeg.label : "Total"}
            </span>
          </div>
        </div>

        <ul className="w-full space-y-2 text-xs">
          {segments.map((seg) => {
            const share = Math.round((seg.value / total) * 100);
            const isHovered = hoveredSeg?.label === seg.label;
            return (
              <li
                key={seg.label}
                onMouseEnter={() => setHoveredSeg(seg)}
                onMouseLeave={() => setHoveredSeg(null)}
                className={`flex cursor-pointer items-center justify-between gap-3 rounded-md px-2 py-1 transition ${
                  isHovered ? "bg-slate-800/80" : ""
                }`}
              >
                <span className="flex items-center gap-2 text-slate-200">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: seg.color }}
                  />
                  {seg.label}
                </span>
                <span className="font-mono text-slate-400">
                  {seg.value} ({share}%)
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </article>
  );
}

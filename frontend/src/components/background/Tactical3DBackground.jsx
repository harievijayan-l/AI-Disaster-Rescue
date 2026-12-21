import { useEffect, useRef } from "react";

const SECTOR_LINKS = [
  { ax: -7, az: 7, bx: 4, bz: 15, color: "#38bdf8" },
  { ax: 6, az: 6, bx: -5, bz: 18, color: "#f43f5e" },
  { ax: -2, az: 10, bx: 8, bz: 12, color: "#f59e0b" },
  { ax: 2, az: 5, bx: -8, bz: 14, color: "#34d399" },
];

export function Tactical3DBackground({ active = true, alertCount = 2 }) {
  const canvasRef = useRef(null);
  const pointerRef = useRef({ x: 0, y: 0 });
  const activeRef = useRef(active);
  const alertCountRef = useRef(alertCount);

  useEffect(() => {
    activeRef.current = active;
  }, [active]);

  useEffect(() => {
    alertCountRef.current = alertCount;
  }, [alertCount]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;

    let ctx = null;
    try {
      ctx = canvas.getContext("2d");
    } catch {
      ctx = null;
    }
    if (!ctx) return undefined;

    let animFrameId = 0;
    let time = 0;

    const particles = Array.from({ length: 48 }, (_, idx) => ({
      x: ((idx * 37) % 28) - 14,
      y: ((idx * 19) % 10) - 5,
      z: 4 + ((idx * 11) % 22),
      speed: 0.018 + (idx % 5) * 0.006,
      isAlert: idx % 7 === 0,
    }));

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(window.innerWidth * dpr);
      canvas.height = Math.floor(window.innerHeight * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const handleMouseMove = (e) => {
      const nx = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 2;
      const ny = (e.clientY / Math.max(1, window.innerHeight) - 0.5) * 2;
      pointerRef.current = { x: nx, y: ny };
    };

    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("mousemove", handleMouseMove, { passive: true });

    const project3D = (x, y, z, width, height) => {
      const tiltX = pointerRef.current.x * 1.4;
      const tiltY = pointerRef.current.y * 0.65;
      const fov = Math.min(width, height) * 0.85;
      const depth = z + 4;
      const scale = fov / Math.max(0.5, depth);
      return {
        sx: width * 0.5 + (x - tiltX) * scale,
        sy: height * 0.44 + (y + 2.8 - tiltY) * scale,
        scale,
      };
    };

    const getTerrainY = (x, z, t) =>
      Math.sin(x * 0.42 + t * 1.1) * 0.55 +
      Math.cos(z * 0.36 - t * 0.85) * 0.48 +
      Math.sin((x + z) * 0.25 + t * 0.6) * 0.28;

    const renderFrame = () => {
      const width = window.innerWidth;
      const height = window.innerHeight;

      if (activeRef.current) {
        time += 0.016;
      }

      ctx.clearRect(0, 0, width, height);

      // Draw 3D perspective wireframe terrain grid
      const cols = 22;
      const rows = 16;
      const xMin = -13;
      const xMax = 13;
      const zMin = 3;
      const zMax = 24;

      const grid = [];
      for (let r = 0; r <= rows; r += 1) {
        const z = zMin + (r / rows) * (zMax - zMin);
        const rowPts = [];
        for (let c = 0; c <= cols; c += 1) {
          const x = xMin + (c / cols) * (xMax - xMin);
          const y = getTerrainY(x, z, time);
          rowPts.push({ ...project3D(x, y, z, width, height), x, y, z });
        }
        grid.push(rowPts);
      }

      for (let r = 0; r <= rows; r += 1) {
        const depthFade = Math.max(0.04, 1 - r / (rows + 2));
        ctx.beginPath();
        for (let c = 0; c <= cols; c += 1) {
          const pt = grid[r][c];
          if (c === 0) ctx.moveTo(pt.sx, pt.sy);
          else ctx.lineTo(pt.sx, pt.sy);
        }
        ctx.strokeStyle = `rgba(56, 189, 248, ${(0.18 * depthFade).toFixed(3)})`;
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      for (let c = 0; c <= cols; c += 1) {
        ctx.beginPath();
        for (let r = 0; r <= rows; r += 1) {
          const pt = grid[r][c];
          if (r === 0) ctx.moveTo(pt.sx, pt.sy);
          else ctx.lineTo(pt.sx, pt.sy);
        }
        ctx.strokeStyle = "rgba(56, 189, 248, 0.09)";
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      // Highlight high-elevation / active nodes on 3D mesh
      for (let r = 1; r < rows; r += 2) {
        for (let c = 1; c < cols; c += 2) {
          const pt = grid[r][c];
          if (pt.y < -0.55) {
            const pulse = 0.45 + 0.35 * Math.sin(time * 3 + c + r);
            ctx.beginPath();
            ctx.arc(pt.sx, pt.sy, Math.max(1.4, pt.scale * 0.05), 0, Math.PI * 2);
            ctx.fillStyle =
              alertCountRef.current > 0 && (c + r) % 4 === 0
                ? `rgba(244, 63, 94, ${pulse.toFixed(2)})`
                : `rgba(56, 189, 248, ${pulse.toFixed(2)})`;
            ctx.fill();
          }
        }
      }

      // Draw 3D live-action dispatch signal arcs
      SECTOR_LINKS.forEach((link, idx) => {
        const ya = getTerrainY(link.ax, link.az, time);
        const yb = getTerrainY(link.bx, link.bz, time);
        const pA = project3D(link.ax, ya, link.az, width, height);
        const pB = project3D(link.bx, yb, link.bz, width, height);

        const midX = (link.ax + link.bx) * 0.5;
        const midZ = (link.az + link.bz) * 0.5;
        const pMid = project3D(midX, -3.2, midZ, width, height);

        ctx.beginPath();
        ctx.moveTo(pA.sx, pA.sy);
        ctx.quadraticCurveTo(pMid.sx, pMid.sy, pB.sx, pB.sy);
        ctx.strokeStyle = `${link.color}38`;
        ctx.lineWidth = 1.4;
        ctx.stroke();

        const progress = (time * (0.35 + idx * 0.07) + idx * 0.25) % 1;
        const inv = 1 - progress;
        const pulseX = inv * inv * pA.sx + 2 * inv * progress * pMid.sx + progress * progress * pB.sx;
        const pulseY = inv * inv * pA.sy + 2 * inv * progress * pMid.sy + progress * progress * pB.sy;

        ctx.beginPath();
        ctx.arc(pulseX, pulseY, 3, 0, Math.PI * 2);
        ctx.fillStyle = link.color;
        ctx.fill();

        const ringRadius = 4 + ((time * 16 + idx * 7) % 18);
        const ringAlpha = Math.max(0, 0.55 - ringRadius / 34);
        ctx.beginPath();
        ctx.ellipse(
          pB.sx,
          pB.sy,
          ringRadius,
          ringRadius * 0.45,
          0,
          0,
          Math.PI * 2
        );
        ctx.strokeStyle = `${link.color}${Math.round(ringAlpha * 255)
          .toString(16)
          .padStart(2, "0")}`;
        ctx.lineWidth = 1.2;
        ctx.stroke();
      });

      // Draw 3D drifting telemetry particles
      particles.forEach((p) => {
        if (activeRef.current) {
          p.z -= p.speed;
          if (p.z < 2.5) p.z = 24;
        }
        const proj = project3D(p.x, p.y - 1.8, p.z, width, height);
        const alpha = Math.max(0.08, Math.min(0.75, 1 - p.z / 26));
        ctx.beginPath();
        ctx.arc(proj.sx, proj.sy, Math.max(1, proj.scale * 0.035), 0, Math.PI * 2);
        ctx.fillStyle = p.isAlert
          ? `rgba(251, 113, 133, ${alpha.toFixed(2)})`
          : `rgba(125, 211, 252, ${alpha.toFixed(2)})`;
        ctx.fill();
      });

      animFrameId = window.requestAnimationFrame(renderFrame);
    };

    animFrameId = window.requestAnimationFrame(renderFrame);

    return () => {
      window.cancelAnimationFrame(animFrameId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("mousemove", handleMouseMove);
    };
  }, []);

  return (
    <div
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden bg-slate-950"
      aria-hidden="true"
    >
      {/* Subtle 3D perspective orbital rings behind canvas */}
      <div className="absolute -top-48 left-1/2 h-[680px] w-[680px] -translate-x-1/2 rounded-full border border-sky-500/15 animate-orbit-3d" />
      <div className="absolute top-1/3 -right-40 h-[480px] w-[480px] rounded-full border border-rose-500/10 animate-orbit-3d" />

      <canvas ref={canvasRef} className="h-full w-full opacity-90" />

      {/* Atmospheric vignette for crisp card contrast */}
      <div className="absolute inset-0 bg-gradient-to-b from-slate-950/35 via-slate-950/20 to-slate-950/85" />
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { LocateFixed } from "lucide-react";

const LAYER_COLORS = {
  disaster: "#f43f5e",
  sos: "#f59e0b",
  team: "#38bdf8",
  shelter: "#10b981",
};

const OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTRIBUTION = "&copy; OpenStreetMap contributors";

const BASEMAPS = {
  dark: {
    label: "Tactical Dark",
    kind: "osm-dark",
    note: "OpenStreetMap + Dark Filter (No API Key)",
  },
  osm: {
    label: "OpenStreetMap",
    kind: "osm-light",
    note: "OpenStreetMap Standard (No API Key)",
  },
  grid: {
    label: "Offline Grid",
    kind: "local-grid",
    note: "Local Canvas Sector Grid (Offline Safe)",
  },
};

const DEFAULT_CENTER = [19.08, 72.87];
const DEFAULT_ZOOM = 11;

function createBaseLayer(kind) {
  if (kind === "local-grid" && typeof L.GridLayer === "function") {
    const SectorGrid = L.GridLayer.extend({
      createTile(coords) {
        const tile = document.createElement("canvas");
        const size = this.getTileSize();
        tile.width = size.x;
        tile.height = size.y;
        const ctx = tile.getContext("2d");
        if (ctx) {
          ctx.fillStyle = "#07101f";
          ctx.fillRect(0, 0, size.x, size.y);

          ctx.strokeStyle = "rgba(56, 189, 248, 0.14)";
          ctx.lineWidth = 1;
          ctx.strokeRect(0, 0, size.x, size.y);

          ctx.strokeStyle = "rgba(56, 189, 248, 0.06)";
          for (let step = 64; step < size.x; step += 64) {
            ctx.beginPath();
            ctx.moveTo(step, 0);
            ctx.lineTo(step, size.y);
            ctx.stroke();

            ctx.beginPath();
            ctx.moveTo(0, step);
            ctx.lineTo(size.x, step);
            ctx.stroke();
          }

          ctx.fillStyle = "rgba(148, 163, 184, 0.45)";
          ctx.font = "10px monospace";
          ctx.fillText(`Z${coords.z} · ${coords.x},${coords.y}`, 8, 16);
        }
        return tile;
      },
    });
    return new SectorGrid({ attribution: "Local Tactical Grid" });
  }

  return L.tileLayer(OSM_TILE_URL, {
    attribution: OSM_ATTRIBUTION,
    maxZoom: 19,
  });
}

export function CommandMap({
  items,
  selectedId,
  onSelectItem,
  legend = null,
  heightClass = "h-[460px]",
  autoFit = false,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const tileLayerRef = useRef(null);
  const layerGroupRef = useRef(null);
  const [mapError, setMapError] = useState(null);
  const [basemap, setBasemap] = useState("dark");
  const [tileWarning, setTileWarning] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    try {
      const map = L.map(containerRef.current, {
        center: DEFAULT_CENTER,
        zoom: DEFAULT_ZOOM,
        zoomControl: true,
      });

      const layer = createBaseLayer(BASEMAPS.dark.kind);
      if (typeof layer.on === "function") {
        layer.on("tileerror", () => setTileWarning(true));
        layer.on("tileload", () => setTileWarning(false));
      }
      tileLayerRef.current = layer.addTo(map);
      layerGroupRef.current = L.layerGroup().addTo(map);
      mapRef.current = map;
    } catch (err) {
      setMapError(err.message || "Interactive map canvas unavailable in this environment.");
    }

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
        tileLayerRef.current = null;
        layerGroupRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    setTileWarning(false);
    if (tileLayerRef.current && typeof map.removeLayer === "function") {
      map.removeLayer(tileLayerRef.current);
    }
    const cfg = BASEMAPS[basemap] || BASEMAPS.dark;
    const layer = createBaseLayer(cfg.kind);
    if (typeof layer.on === "function") {
      layer.on("tileerror", () => setTileWarning(true));
      layer.on("tileload", () => setTileWarning(false));
    }
    tileLayerRef.current = layer.addTo(map);
  }, [basemap]);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();

    items.forEach((item) => {
      const lat = Number(item.lat);
      const lng = Number(item.lng);
      if (!Number.isFinite(lat) || !Number.isFinite(lng) || lat < -90 || lat > 90 || lng < -180 || lng > 180) {
        return;
      }
      const color = item.markerColor || LAYER_COLORS[item.layerType] || "#94a3b8";
      const isSelected = item.id === selectedId;
      const shouldPulse =
        item.layerType === "sos" ||
        item.badge === "CRITICAL" ||
        (item.layerType === "disaster" && item.badge === "Critical");

      let marker;
      if (typeof L.divIcon === "function" && typeof L.marker === "function") {
        const icon = L.divIcon({
          className: "command-marker-wrap",
          iconSize: [24, 24],
          iconAnchor: [12, 12],
          html: `
            <div class="command-marker ${isSelected ? "command-marker-selected" : ""}">
              ${
                shouldPulse
                  ? `<span class="command-marker-pulse" style="background:${color};"></span>`
                  : ""
              }
              <span class="command-marker-core" style="background:${color};"></span>
            </div>
          `,
        });
        marker = L.marker([lat, lng], { icon });
      } else {
        marker = L.circleMarker([lat, lng], {
          radius: isSelected ? 11 : item.layerType === "disaster" ? 9 : 7,
          color: isSelected ? "#ffffff" : color,
          weight: isSelected ? 3 : 2,
          fillColor: color,
          fillOpacity: 0.78,
        });
      }

      const labelCode = item.code || item.id;
      marker.bindTooltip(`${labelCode} · ${item.title}`, { direction: "top" });
      marker.on("click", () => {
        if (onSelectItem) onSelectItem(item);
      });
      marker.addTo(group);
    });

    const map = mapRef.current;
    if (autoFit && map && !selectedId && typeof L.latLngBounds === "function") {
      const validPoints = items
        .map((it) => [Number(it.lat), Number(it.lng)])
        .filter(([la, lo]) => Number.isFinite(la) && Number.isFinite(lo) && la >= -90 && la <= 90 && lo >= -180 && lo <= 180);
      if (validPoints.length === 1 && typeof map.setView === "function") {
        map.setView(validPoints[0], 12);
      } else if (validPoints.length > 1 && typeof map.fitBounds === "function") {
        map.fitBounds(L.latLngBounds(validPoints).pad(0.18), { maxZoom: 13 });
      }
    }
  }, [items, selectedId, onSelectItem, autoFit]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedId) return;
    const match = items.find((item) => item.id === selectedId);
    if (match) {
      const lat = Number(match.lat);
      const lng = Number(match.lng);
      if (Number.isFinite(lat) && Number.isFinite(lng) && lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180) {
        map.flyTo([lat, lng], 13, { duration: 0.45 });
      }
    }
  }, [selectedId, items]);

  const handleResetView = () => {
    if (mapRef.current) {
      mapRef.current.flyTo(DEFAULT_CENTER, DEFAULT_ZOOM, { duration: 0.4 });
    }
  };

  if (mapError) {
    return (
      <div className="flex h-[460px] items-center justify-center rounded-xl border border-slate-800 bg-slate-950 p-6 text-center text-sm text-slate-400">
        {mapError}
      </div>
    );
  }

  const activeBasemap = BASEMAPS[basemap] || BASEMAPS.dark;

  return (
    <div className="relative overflow-hidden rounded-xl border border-slate-800/90 bg-slate-950 shadow-lg shadow-slate-950/50">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900/90 px-4 py-2.5 text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          {Object.entries(BASEMAPS).map(([key, cfg]) => (
            <button
              key={key}
              type="button"
              onClick={() => setBasemap(key)}
              className={`rounded-md px-2.5 py-1 font-medium transition ${
                basemap === key
                  ? "bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/40"
                  : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"
              }`}
            >
              {cfg.label}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={handleResetView}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-300 transition hover:border-slate-600 hover:text-white"
        >
          <LocateFixed className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
          Reset Sector View
        </button>
      </div>

      {tileWarning && basemap !== "grid" && (
        <div className="flex items-center justify-between gap-2 border-b border-amber-500/30 bg-amber-500/10 px-4 py-1.5 text-[11px] text-amber-200">
          <span>
            OpenStreetMap tiles could not load from this network. Switch to Offline Grid for local
            tactical coordinates.
          </span>
          <button
            type="button"
            onClick={() => setBasemap("grid")}
            className="shrink-0 rounded bg-amber-400/20 px-2 py-0.5 font-medium text-amber-200 hover:bg-amber-400/30"
          >
            Switch to Offline Grid
          </button>
        </div>
      )}

      <div
        ref={containerRef}
        className={`z-0 ${heightClass} w-full ${basemap === "dark" ? "map-tactical-dark" : ""}`}
        aria-label="Disaster command tactical map"
      />

      <div className="flex flex-wrap items-center gap-4 border-t border-slate-800 bg-slate-900/90 px-4 py-2.5 text-xs text-slate-300">
        {legend ? (
          legend.map((entry) => (
            <span key={entry.label} className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: entry.color, boxShadow: `0 0 8px ${entry.color}` }}
              />
              {entry.label}
            </span>
          ))
        ) : (
          <>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-rose-500 shadow-[0_0_8px_#f43f5e]" />{" "}
              Disasters
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500 shadow-[0_0_8px_#f59e0b]" />{" "}
              SOS Beacons
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-sky-400 shadow-[0_0_8px_#38bdf8]" />{" "}
              Rescue Units
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500 shadow-[0_0_8px_#10b981]" />{" "}
              Shelters
            </span>
          </>
        )}
        <span className="ml-auto text-[11px] text-slate-400">{activeBasemap.note}</span>
      </div>
    </div>
  );
}

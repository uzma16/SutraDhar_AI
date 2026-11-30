import { useState } from 'react';
import { FACILITY_META, type Facility, type WardImpact } from '@/data/model';
import type { BasemapTiles } from '@/data/live';
import { riskColor, riskLabel } from './ui';

const FOREST = '#0d6a4c';
const INK = '#103d2c';

function deepRisk(v: number): string {
  if (v >= 75) return '#b91c1c';
  if (v >= 50) return '#c2410c';
  if (v >= 25) return '#a16207';
  return '#15803d';
}

function brightRisk(v: number): string {
  if (v >= 75) return '#ef4444';
  if (v >= 50) return '#fb923c';
  if (v >= 25) return '#facc15';
  return '#22c55e';
}

const HUD =
  'rounded-2xl border border-[#e7dfce] bg-[#fffdf7]/95 shadow-[0_22px_44px_-30px_rgba(16,61,44,0.55)] backdrop-blur-md';

function polyPoints(polygon: [number, number][]): string {
  return polygon.map(([x, y]) => `${x},${y}`).join(' ');
}

function centroid(polygon: [number, number][]): [number, number] {
  const xs = polygon.map((p) => p[0]);
  const ys = polygon.map((p) => p[1]);
  return [xs.reduce((a, b) => a + b, 0) / xs.length, ys.reduce((a, b) => a + b, 0) / ys.length];
}

export type MapMode = 'overall' | 'heat' | 'power' | 'water' | 'access';

const MODES: { id: MapMode; label: string }[] = [
  { id: 'overall', label: 'Composite' },
  { id: 'heat', label: 'Heat stress' },
  { id: 'power', label: 'Grid risk' },
  { id: 'water', label: 'Water risk' },
  { id: 'access', label: 'Access risk' },
];

const LABEL_OFFSETS: [number, number][] = [
  [0, 0],
  [0, 5.2],
  [0, -5.2],
  [-5, 0],
  [5, 0],
  [-5.2, 5.2],
  [5.2, 5.2],
  [-5.2, -5.2],
  [5.2, -5.2],
];

function labelOffset(cx: number, cy: number, facilities: Facility[]): [number, number] {
  const nearest = Math.min(...facilities.map((f) => Math.hypot(cx - f.x, cy - f.y)));
  if (nearest >= 5) return [0, 0];
  let best: [number, number] = [0, 0];
  let bestDistance = -Infinity;
  for (const [dx, dy] of LABEL_OFFSETS) {
    const min = Math.min(...facilities.map((f) => Math.hypot(cx + dx - f.x, cy + dy - f.y)));
    if (min > bestDistance) {
      bestDistance = min;
      best = [dx, dy];
    }
  }
  return best;
}

function FacilityGlyph({ type, color = INK }: { type: Facility['type']; color?: string }) {
  if (type === 'hospital') {
    return <path d="M-0.42 -0.12H-0.12V-0.42H0.12V-0.12H0.42V0.12H0.12V0.42H-0.12V0.12H-0.42Z" fill={color} />;
  }
  if (type === 'substation') {
    return <path d="M0.2 -0.52L-0.3 0.06H-0.03L-0.18 0.54L0.3 -0.08H0.02Z" fill={color} />;
  }
  if (type === 'water') {
    return <path d="M0 -0.5C0.3 -0.16 0.36 0.05 0.36 0.16A0.36 0.36 0 1 1 -0.36 0.16C-0.36 0.05 -0.3 -0.16 0 -0.5Z" fill={color} />;
  }
  return (
    <g stroke={color} strokeWidth="0.13" strokeLinecap="round">
      <line x1="-0.4" y1="0" x2="0.4" y2="0" />
      <line x1="-0.4" y1="0" x2="0.4" y2="0" transform="rotate(60)" />
      <line x1="-0.4" y1="0" x2="0.4" y2="0" transform="rotate(120)" />
    </g>
  );
}

function Corner({ pos }: { pos: 'tl' | 'tr' | 'bl' | 'br' }) {
  const placement = {
    tl: 'left-4 top-4 border-l border-t rounded-tl-sm',
    tr: 'right-4 top-4 border-r border-t rounded-tr-sm',
    bl: 'left-4 bottom-4 border-l border-b rounded-bl-sm',
    br: 'right-4 bottom-4 border-r border-b rounded-br-sm',
  }[pos];
  return <span className={`pointer-events-none absolute z-10 h-3 w-3 border-[#c9a961]/55 ${placement}`} />;
}

export function CityMap({
  impacts,
  facilities,
  basemap,
  visibleTypes,
  onToggleType,
  height = '100%',
  compact = false,
  cityLabel = 'Greater Chennai · GCC wards',
  center = [80.2707, 13.0827],
  sources = 'Boundaries DataMeet · Heat SUHII · Assets © OpenStreetMap',
}: {
  impacts: WardImpact[];
  facilities: Facility[];
  basemap?: BasemapTiles | null;
  visibleTypes: Record<Facility['type'], boolean>;
  onToggleType: (t: Facility['type']) => void;
  height?: string;
  compact?: boolean;
  cityLabel?: string;
  center?: [number, number];
  sources?: string;
}) {
  const [mode, setMode] = useState<MapMode>('overall');
  const [hoverWard, setHoverWard] = useState<string | null>(null);
  const [hoverFac, setHoverFac] = useState<Facility | null>(null);
  const [failedBasemap, setFailedBasemap] = useState<BasemapTiles | null>(null);
  const [zoom, setZoom] = useState(1);
  const showBasemap = Boolean(basemap) && failedBasemap !== basemap;
  const zoomBy = (d: number) => setZoom((z) => Math.min(2.4, Math.max(1, Number((z + d).toFixed(2)))));
  const latLabel = `${Math.abs(center[1]).toFixed(2)}°${center[1] >= 0 ? 'N' : 'S'}`;
  const lonLabel = `${Math.abs(center[0]).toFixed(2)}°${center[0] >= 0 ? 'E' : 'W'}`;

  // With 200 wards on one canvas, only the highest-risk wards carry inline labels.
  const labelIds = new Set(
    [...impacts]
      .sort((a, b) => b.overall - a.overall)
      .slice(0, 6)
      .map((i) => i.ward.id),
  );
  if (hoverWard) labelIds.add(hoverWard);

  const valueOf = (w: WardImpact): number =>
    mode === 'overall' ? w.overall : mode === 'heat' ? w.heatStress : mode === 'power' ? w.outageRisk : mode === 'water' ? w.waterRisk : w.accessRisk;

  const hoveredWard = impacts.find((i) => i.ward.id === hoverWard);
  const modeLabel = MODES.find((m) => m.id === mode)!.label;

  const average = (fn: (w: WardImpact) => number) =>
    impacts.length ? impacts.reduce((a, w) => a + fn(w), 0) / impacts.length : 0;

  const sectorLoads = [
    { label: 'Heat', value: average((w) => w.heatStress), color: '#d98b53' },
    { label: 'Grid', value: average((w) => w.outageRisk), color: '#d9a441' },
    { label: 'Water', value: average((w) => w.waterRisk), color: '#6a9b96' },
    { label: 'Access', value: average((w) => w.accessRisk), color: '#7fa88d' },
  ];

  const topWards = [...impacts].sort((a, b) => b.overall - a.overall).slice(0, 3);

  return (
    <div
      className="relative w-full h-full overflow-hidden rounded-xl2"
      style={{
        minHeight: 420,
        height,
        background: 'radial-gradient(125% 100% at 22% -12%, #fbf8ef 0%, #f5f0e3 46%, #eee7d7 100%)',
        border: '1px solid #ddd2bb',
        boxShadow: '0 26px 60px -46px rgba(16,61,44,0.7), inset 0 1px 0 rgba(255,255,255,0.9), inset 0 0 70px rgba(201,169,97,0.07)',
      }}
    >
      {!showBasemap && (
        <img
          src="/atlas-basemap.png"
          alt=""
          aria-hidden
          className="pointer-events-none absolute inset-0 h-full w-full select-none object-cover"
          style={{ filter: 'saturate(0.78) contrast(0.96) brightness(1.04)' }}
          draggable={false}
        />
      )}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'linear-gradient(180deg, rgba(247,242,231,0.16) 0%, rgba(247,242,231,0.06) 42%, rgba(241,233,216,0.18) 100%), radial-gradient(120% 90% at 50% 40%, rgba(244,238,225,0) 44%, rgba(236,227,208,0.3) 100%)',
        }}
      />
      <div
        className="pointer-events-none absolute inset-0 animate-atlas-breathe"
        style={{
          backgroundImage:
            'radial-gradient(52% 52% at 82% 16%, rgba(25,174,112,0.11), transparent 70%), radial-gradient(46% 46% at 10% 90%, rgba(201,169,97,0.15), transparent 72%)',
        }}
      />
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.045] mix-blend-multiply"
        style={{
          backgroundImage:
            "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='2' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='180' height='180' filter='url(%23n)' opacity='0.6'/></svg>\")",
          backgroundSize: '180px 180px',
        }}
      />
      <div className="pointer-events-none absolute inset-[7px] rounded-[15px] border border-[#c9a961]/22" />
      <div
        className="pointer-events-none absolute inset-x-0 h-px animate-scan-line"
        style={{ background: 'linear-gradient(90deg, transparent, rgba(201,169,97,0.5), transparent)' }}
      />
      <Corner pos="tl" />
      <Corner pos="tr" />
      <Corner pos="bl" />
      <Corner pos="br" />

      <svg viewBox="-6 -8 112 118" className="absolute inset-0 w-full h-full" preserveAspectRatio="xMidYMid meet">
        <defs>
          <linearGradient id="wardSheen" x1="0" y1="0" x2="0.45" y2="1">
            <stop offset="0" stopColor="#ffffff" stopOpacity="0.42" />
            <stop offset="0.55" stopColor="#ffffff" stopOpacity="0.08" />
            <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
          </linearGradient>
          <filter id="wardLift" x="-30%" y="-30%" width="160%" height="160%">
            <feDropShadow dx="0" dy="0.9" stdDeviation="1.3" floodColor={INK} floodOpacity="0.24" />
          </filter>
          <filter id="badgeShadow" x="-80%" y="-80%" width="260%" height="260%">
            <feDropShadow dx="0" dy="0.35" stdDeviation="0.4" floodColor={INK} floodOpacity="0.4" />
          </filter>
          {impacts.map((imp) => {
            const active = hoverWard === imp.ward.id;
            const c = brightRisk(valueOf(imp));
            const mid = riskColor(valueOf(imp));
            const dc = deepRisk(valueOf(imp));
            return (
              <linearGradient key={imp.ward.id} id={`ward-${imp.ward.id}`} x1="0" y1="0" x2="0.25" y2="1">
                <stop offset="0%" stopColor={c} stopOpacity={active ? 0.88 : 0.78} />
                <stop offset="55%" stopColor={mid} stopOpacity={active ? 0.68 : 0.58} />
                <stop offset="100%" stopColor={dc} stopOpacity={active ? 0.52 : 0.42} />
              </linearGradient>
            );
          })}
        </defs>

        <g transform={`translate(50 51) scale(${zoom}) translate(-50 -51)`} style={{ transition: 'transform 0.6s cubic-bezier(0.22,1,0.36,1)' }}>
        {showBasemap && basemap && (
          <g pointerEvents="none">
            {basemap.tiles.map((tile) => (
              <image
                key={tile.href}
                href={tile.href}
                x={tile.x}
                y={tile.y}
                width={tile.width}
                height={tile.height}
                preserveAspectRatio="none"
                style={{ filter: 'saturate(0.62) contrast(0.95) brightness(1.07)' }}
                onError={() => setFailedBasemap(basemap)}
              />
            ))}
            <rect
              x={basemap.extent.x}
              y={basemap.extent.y}
              width={basemap.extent.width}
              height={basemap.extent.height}
              fill="#f7f2e4"
              opacity="0.22"
            />
          </g>
        )}
        {impacts.map((imp, idx) => {
          const dc = deepRisk(valueOf(imp));
          const active = hoverWard === imp.ward.id;
          return (
            <g
              key={`fill-${imp.ward.id}`}
              onMouseEnter={() => setHoverWard(imp.ward.id)}
              onMouseLeave={() => setHoverWard(null)}
              filter={active ? 'url(#wardLift)' : undefined}
              style={{
                cursor: 'pointer',
                opacity: hoverWard && !active ? 0.36 : 1,
                transition: 'opacity 0.35s ease',
                animation: `fade-up 0.7s cubic-bezier(0.16,1,0.3,1) ${Math.min(idx * 0.012, 0.5)}s both`,
              }}
            >
              <polygon
                points={polyPoints(imp.ward.polygon)}
                fill="none"
                stroke={dc}
                strokeWidth={active ? 1.6 : 0.9}
                strokeOpacity={active ? 0.55 : 0.3}
                strokeLinejoin="round"
                pointerEvents="none"
              />
              <polygon
                points={polyPoints(imp.ward.polygon)}
                fill={`url(#ward-${imp.ward.id})`}
                stroke={dc}
                strokeOpacity={active ? 1 : 0.8}
                strokeWidth={active ? 0.72 : 0.5}
                strokeLinejoin="round"
                style={{ transition: 'stroke-width 0.3s ease, stroke-opacity 0.3s ease' }}
              />
              <polygon points={polyPoints(imp.ward.polygon)} fill="url(#wardSheen)" pointerEvents="none" />
              <polygon points={polyPoints(imp.ward.polygon)} fill="none" stroke="#ffffff" strokeOpacity={active ? 0.6 : 0.35} strokeWidth="0.12" strokeLinejoin="round" />
            </g>
          );
        })}

        {!compact && impacts.map((imp, idx) => {
          if (!labelIds.has(imp.ward.id)) return null;
          const v = valueOf(imp);
          const c = deepRisk(v);
          const [cx, cy] = centroid(imp.ward.polygon);
          const active = hoverWard === imp.ward.id;
          const [ox, oy] = labelOffset(cx, cy, facilities);
          return (
            <g
              key={`label-${imp.ward.id}`}
              pointerEvents="none"
              style={{ animation: `fade-in 0.8s ease ${Math.min(idx * 0.02, 0.4)}s both`, opacity: hoverWard && !active ? 0.32 : 1, transition: 'opacity 0.35s ease' }}
            >
              <text
                x={cx + ox}
                y={cy - 2.4 + oy}
                textAnchor="middle"
                fontSize={2.8}
                letterSpacing="0.05"
                fontFamily="DM Serif Display, Georgia, serif"
                fill={INK}
                fillOpacity={active ? 1 : 0.98}
                stroke="#fdf8ec"
                strokeWidth="0.62"
                strokeOpacity="0.95"
                paintOrder="stroke"
              >
                {imp.ward.name}
              </text>
              <text
                x={cx + ox}
                y={cy + 1.7 + oy}
                textAnchor="middle"
                fontSize={2.5}
                fontFamily="IBM Plex Mono, monospace"
                fontWeight="600"
                fill={c}
                stroke="#fdf8ec"
                strokeWidth="0.44"
                strokeOpacity="0.9"
                paintOrder="stroke"
              >
                {Math.round(v)}
              </text>
              {!compact && (
                <text
                  x={cx + ox}
                  y={cy + 3.95 + oy}
                  textAnchor="middle"
                  fontSize="1.05"
                  letterSpacing="0.3"
                  fontFamily="IBM Plex Mono, monospace"
                  fill={INK}
                  fillOpacity="0.55"
                  stroke="#fdf8ec"
                  strokeWidth="0.3"
                  strokeOpacity="0.6"
                  paintOrder="stroke"
                >
                  {imp.ward.id}
                </text>
              )}
            </g>
          );
        })}

        {!compact && facilities.filter((f) => visibleTypes[f.type]).map((f, idx) => {
          const meta = FACILITY_META[f.type];
          const active = hoverFac?.id === f.id;
          return (
            <g
              key={f.id}
              transform={`translate(${f.x},${f.y})`}
              onMouseEnter={() => setHoverFac(f)}
              onMouseLeave={() => setHoverFac(null)}
              style={{ cursor: 'pointer' }}
            >
              <g style={{ animation: `fade-in 0.7s ease ${Math.min(0.25 + idx * 0.04, 1.4)}s both` }}>
                <circle r={active ? 4.2 : 3.4} fill={meta.color} opacity={active ? 0.22 : 0.12} />
                <circle
                  r="2.3"
                  fill="none"
                  stroke={meta.color}
                  strokeOpacity="0.42"
                  strokeWidth="0.16"
                  className="animate-pulse-ring"
                  style={{ transformOrigin: 'center', transformBox: 'fill-box' }}
                />
                <g filter="url(#badgeShadow)">
                  <circle r={active ? 2.15 : 1.95} fill="#fffdf7" stroke={meta.color} strokeWidth="0.3" />
                  <g transform="scale(1.12)">
                    <FacilityGlyph type={f.type} color={meta.color} />
                  </g>
                </g>
              </g>
              <circle r="4.6" fill="transparent" />
            </g>
          );
        })}
        </g>
      </svg>

      {!compact && (
        <div className="pointer-events-none absolute bottom-4 left-1/2 z-10 hidden -translate-x-1/2 flex-col items-center gap-1 lg:flex">
          <div className="font-mono text-[7.5px] uppercase tracking-[0.3em] text-ink-400">{cityLabel}</div>
          <div className="font-mono text-[6.5px] tracking-[0.14em] text-ink-300">
            {showBasemap ? 'Basemap © MapTiler · ' : ''}{sources}
          </div>
        </div>
      )}

      {!compact && (
        <div className={`${HUD} absolute left-4 top-4 z-20 flex max-w-[calc(100%-10rem)] flex-wrap gap-1 rounded-full p-1`}>
        {MODES.map((m) => {
          const active = mode === m.id;
          return (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`rounded-full px-3 py-1.5 text-[10.5px] font-600 tracking-wide transition-all duration-300 ${
                active ? 'text-[#f8f4e8]' : 'text-ink-500 hover:bg-pulse-50 hover:text-ink-800'
              }`}
              style={
                active
                  ? { background: FOREST, boxShadow: '0 6px 16px -8px rgba(13,106,76,0.8)' }
                  : undefined
              }
            >
              {m.label}
            </button>
          );
        })}
        </div>
      )}

      {!compact && (
        <div className={`${HUD} absolute right-4 top-4 z-20 flex items-center gap-2 rounded-full px-3 py-1.5`}>
          <span className="relative flex h-1.5 w-1.5">
            <span className="absolute inline-flex h-full w-full rounded-full bg-jade-400 opacity-60 animate-ping" />
            <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-jade-500" />
          </span>
          <span className="font-mono text-[8.5px] uppercase tracking-[0.2em] text-ink-500">Live · {latLabel} {lonLabel}</span>
        </div>
      )}

      {!compact && (
        <div className={`${HUD} absolute right-4 top-16 z-20 flex flex-col overflow-hidden rounded-xl`}>
        <button
          type="button"
          onClick={() => zoomBy(0.35)}
          aria-label="Zoom in"
          className="flex h-8 w-8 items-center justify-center border-b border-[#eee7d8] text-[16px] leading-none text-ink-600 transition-colors hover:bg-[#f5f0e3] hover:text-ink-900"
        >
          +
        </button>
        <button
          type="button"
          onClick={() => zoomBy(-0.35)}
          aria-label="Zoom out"
          className="flex h-8 w-8 items-center justify-center border-b border-[#eee7d8] text-[16px] leading-none text-ink-600 transition-colors hover:bg-[#f5f0e3] hover:text-ink-900"
        >
          −
        </button>
        <button
          type="button"
          onClick={() => setZoom(1)}
          aria-label="Reset view"
          className="flex h-8 w-8 items-center justify-center text-[12px] leading-none text-ink-500 transition-colors hover:bg-[#f5f0e3] hover:text-ink-900"
        >
          ⟲
        </button>
        </div>
      )}

      {!compact && (
        <div className="pointer-events-none absolute left-5 top-20 z-10 hidden w-32 xl:block">
        <div className={`${HUD} p-3.5`}>
          <div className="font-mono text-[8px] uppercase tracking-[0.22em] text-ink-400">Sector load</div>
          <div className="mt-3 space-y-2.5">
            {sectorLoads.map((s) => (
              <div key={s.label}>
                <div className="flex items-baseline justify-between">
                  <span className="text-[9px] text-ink-500">{s.label}</span>
                  <span className="font-mono text-[9px] text-ink-700">{Math.round(s.value)}</span>
                </div>
                <div className="mt-1 h-[3px] overflow-hidden rounded-full bg-[#ede7d8]">
                  <div
                    className="h-full rounded-full transition-all duration-700"
                    style={{ width: `${Math.min(100, s.value)}%`, background: `linear-gradient(90deg, ${s.color}88, ${s.color})` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
        </div>
      )}

      {!compact && (
        <div className="pointer-events-none absolute right-5 top-44 z-10 hidden w-36 2xl:block">
        <div className={`${HUD} p-3.5`}>
          <div className="font-mono text-[8px] uppercase tracking-[0.22em] text-ink-400">Priority watch</div>
          <div className="mt-2.5 divide-y divide-[#eee7d8]">
            {topWards.map((w, i) => (
              <div key={w.ward.id} className="flex items-center gap-2 py-2 first:pt-0 last:pb-0">
                <span className="font-mono text-[8px] text-ink-300">{String(i + 1).padStart(2, '0')}</span>
                <div className="min-w-0 flex-1">
                  <div className="truncate font-editorial text-[11px] leading-tight text-ink-800">{w.ward.name}</div>
                  <div className="mt-1 h-[2px] overflow-hidden rounded-full bg-[#ede7d8]">
                    <div className="h-full rounded-full" style={{ width: `${Math.min(100, w.overall)}%`, background: riskColor(w.overall) }} />
                  </div>
                </div>
                <span className="font-mono text-[9px]" style={{ color: riskColor(w.overall) }}>{Math.round(w.overall)}</span>
              </div>
            ))}
          </div>
        </div>
        </div>
      )}

      {!compact && (
        <div className={`${HUD} absolute bottom-4 left-4 z-20 px-3.5 py-2.5`}>
        <div className="font-mono text-[8px] uppercase tracking-[0.22em] text-ink-400">Overlays</div>
        <div className="mt-2 space-y-1.5">
          {(Object.keys(FACILITY_META) as Facility['type'][]).map((t) => {
            const visible = visibleTypes[t];
            const count = facilities.filter((f) => f.type === t).length;
            return (
              <button
                key={t}
                type="button"
                onClick={() => onToggleType(t)}
                className={`group flex w-full items-center gap-2 text-[10px] transition-opacity duration-200 ${visible ? 'opacity-100' : 'opacity-35'}`}
              >
                <span
                  className="h-2 w-2 shrink-0 rounded-[2px] transition-transform duration-200 group-hover:scale-125"
                  style={{ background: FACILITY_META[t].color }}
                />
                <span className="text-ink-600 transition-colors group-hover:text-ink-900">{FACILITY_META[t].label}</span>
                <span className="ml-auto font-mono text-[8px] text-ink-300">{String(count).padStart(2, '0')}</span>
              </button>
            );
          })}
        </div>
        </div>
      )}

      {!compact && (
        <div className={`${HUD} absolute bottom-4 right-4 z-20 w-[158px] px-3.5 py-3`}>
        <div className="flex items-center justify-between">
          <span className="font-mono text-[8px] uppercase tracking-[0.22em] text-ink-400">Risk level</span>
          <span className="font-mono text-[7.5px] text-ink-300">0—100</span>
        </div>
        <div className="mt-2.5 space-y-1.5">
          {[
            { c: '#dc2626', l: 'Critical', r: '≥ 75' },
            { c: '#f97316', l: 'High', r: '50—74' },
            { c: '#eab308', l: 'Moderate', r: '25—49' },
            { c: '#16a34a', l: 'Low', r: '≤ 24' },
          ].map((row) => (
            <div key={row.l} className="flex items-center gap-2">
              <span className="h-1.5 w-1.5 rounded-full" style={{ background: row.c }} />
              <span className="text-[9.5px] text-ink-600">{row.l}</span>
              <span className="ml-auto font-mono text-[8px] text-ink-400">{row.r}</span>
            </div>
          ))}
        </div>
        <div className="mt-2.5 flex items-center justify-between border-t border-[#eee7d8] pt-2">
          <span className="font-mono text-[7.5px] uppercase tracking-[0.18em] text-ink-400">{modeLabel}</span>
          <span className="font-mono text-[7.5px] text-ink-300">GCC · {impacts.length} WARDS</span>
        </div>
        </div>
      )}

      {!compact && hoveredWard && !hoverFac && (
        <div className="absolute right-4 top-16 z-30 w-60 overflow-hidden rounded-2xl border border-[#e7dfce] bg-[#fffdf7]/95 p-4 shadow-panel-lg animate-fade-in">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="font-mono text-[8px] uppercase tracking-[0.24em] text-ink-400">
                {hoveredWard.ward.zone ? `${hoveredWard.ward.zone} zone` : 'Ward profile'}
              </div>
              <div className="mt-1 font-editorial text-[17px] leading-tight text-ink-900">{hoveredWard.ward.name}</div>
            </div>
            <span className="shrink-0 rounded-full border border-[#e3dac6] bg-[#f7f3e8] px-2 py-0.5 font-mono text-[9px] text-ink-500">{hoveredWard.ward.id}</span>
          </div>
          <div className="my-3 h-px bg-gradient-to-r from-[#c9a961]/60 via-[#e7dfce] to-transparent" />
          <div className="space-y-1.5 text-[10.5px]">
            <div className="flex justify-between"><span className="text-ink-400">Population</span><span className="font-mono text-ink-800">{(hoveredWard.ward.population / 1000).toFixed(0)}K</span></div>
            <div className="flex justify-between"><span className="text-ink-400">Vulnerability index</span><span className="font-mono text-ink-800">{hoveredWard.ward.vulnerability}</span></div>
            <div className="flex justify-between"><span className="text-ink-400">Heat island</span><span className="font-mono text-ink-800">{hoveredWard.ward.heatIsland >= 0 ? '+' : '−'}{Math.abs(hoveredWard.ward.heatIsland).toFixed(1)}°C</span></div>
            <div className="flex justify-between"><span className="text-ink-400">Exposed</span><span className="font-mono text-ink-800">{(hoveredWard.affectedVulnerable / 1000).toFixed(1)}K</span></div>
          </div>
          <div className="mt-3 flex items-end justify-between border-t border-[#eee7d8] pt-2.5">
            <div>
              <div className="text-[9px] uppercase tracking-wider text-ink-400">Composite risk</div>
              <div className="text-[10px] font-600" style={{ color: riskColor(hoveredWard.overall) }}>{riskLabel(hoveredWard.overall)}</div>
            </div>
            <span className="font-editorial text-2xl leading-none" style={{ color: riskColor(hoveredWard.overall) }}>{Math.round(hoveredWard.overall)}</span>
          </div>
          <div className="mt-2 h-[3px] overflow-hidden rounded-full bg-[#eee7d8]">
            <div className="h-full rounded-full" style={{ width: `${Math.min(100, hoveredWard.overall)}%`, background: riskColor(hoveredWard.overall) }} />
          </div>
        </div>
      )}

      {hoverFac && !compact && (
        <div className="absolute right-4 top-16 z-30 w-60 overflow-hidden rounded-2xl border border-[#e7dfce] bg-[#fffdf7]/95 p-4 shadow-panel-lg animate-fade-in">
          <div className="font-mono text-[8px] uppercase tracking-[0.24em] text-ink-400">Critical asset</div>
          <div className="mt-2 flex items-center gap-2.5">
            <span
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border bg-white"
              style={{ borderColor: `${FACILITY_META[hoverFac.type].color}66` }}
            >
              <svg viewBox="-0.7 -0.7 1.4 1.4" className="h-3 w-3">
                <FacilityGlyph type={hoverFac.type} color={FACILITY_META[hoverFac.type].color} />
              </svg>
            </span>
            <div className="font-editorial text-[15px] leading-tight text-ink-900">{hoverFac.name}</div>
          </div>
          <div className="my-3 h-px bg-gradient-to-r from-[#c9a961]/60 via-[#e7dfce] to-transparent" />
          <div className="space-y-1.5 text-[10.5px]">
            <div className="flex justify-between"><span className="text-ink-400">Type</span><span className="text-ink-800">{FACILITY_META[hoverFac.type].label}</span></div>
            <div className="flex justify-between"><span className="text-ink-400">Capacity</span><span className="font-mono text-ink-800">{hoverFac.capacity.toLocaleString()}</span></div>
            <div className="flex justify-between"><span className="text-ink-400">Ward</span><span className="max-w-[120px] truncate font-mono text-ink-800" title={hoverFac.wardName ?? hoverFac.ward}>{hoverFac.wardName ?? hoverFac.ward}</span></div>
          </div>
          <div className="mt-3 flex items-end justify-between border-t border-[#eee7d8] pt-2.5">
            <span className="text-[9px] uppercase tracking-wider text-ink-400">Criticality</span>
            <span className="font-editorial text-2xl leading-none text-ink-900">{hoverFac.criticality}<span className="ml-0.5 font-mono text-[9px] text-ink-300">/100</span></span>
          </div>
        </div>
      )}
    </div>
  );
}
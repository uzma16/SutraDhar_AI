import { useId } from 'react';
import { riskColor } from './ui';

export function BarRow({ label, value, max = 100, unit = '', color }: { label: string; value: number; max?: number; unit?: string; color?: string }) {
  const c = color ?? riskColor(value);
  return (
    <div className="flex items-center gap-3">
      <span className="w-28 shrink-0 text-[12px] text-ink-600 truncate">{label}</span>
      <div className="flex-1 h-2 rounded-full bg-ink-100 overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-700 ease-out"
          style={{ width: `${Math.min(100, (value / max) * 100)}%`, background: c }}
        />
      </div>
      <span className="w-16 shrink-0 text-right font-mono text-[11px] text-ink-700">
        {typeof value === 'number' ? (Number.isInteger(value) ? value : value.toFixed(1)) : value}{unit}
      </span>
    </div>
  );
}

// Smooth line chart with area fill, two series support
export function LineChart({
  series,
  yLabel,
  xLabels,
  height = 180,
}: {
  series: { name: string; color: string; data: number[]; dashed?: boolean }[];
  yLabel?: string;
  xLabels: string[];
  height?: number;
}) {
  const gid = useId().replace(/:/g, '');
  const W = 560;
  const H = height;
  const padL = 34, padR = 12, padT = 12, padB = 24;
  const all = series.flatMap((s) => s.data);
  const maxV = Math.max(10, ...all) * 1.1;
  const n = Math.max(...series.map((s) => s.data.length));
  const px = (i: number) => padL + (i / (n - 1)) * (W - padL - padR);
  const py = (v: number) => padT + (1 - v / maxV) * (H - padT - padB);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height }}>
      <defs>
        {series.map((s, si) => (
          <linearGradient key={si} id={`${gid}-g${si}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={s.color} stopOpacity="0.25" />
            <stop offset="100%" stopColor={s.color} stopOpacity="0" />
          </linearGradient>
        ))}
      </defs>
      {[0, 0.25, 0.5, 0.75, 1].map((f) => (
        <g key={f}>
          <line x1={padL} x2={W - padR} y1={py(maxV * f)} y2={py(maxV * f)} stroke="#eceef2" strokeWidth="1" />
          <text x={padL - 6} y={py(maxV * f) + 3} textAnchor="end" fontSize="9" fill="#8492ab" fontFamily="IBM Plex Mono">
            {Math.round(maxV * f)}
          </text>
        </g>
      ))}
      {yLabel && (
        <text x={6} y={14} fontSize="9" fill="#8492ab" fontFamily="IBM Plex Mono" transform={`rotate(-90 10 ${padT + 40})`}>
          {yLabel}
        </text>
      )}
      {series.map((s, si) => {
        const pts = s.data.map((v, i) => `${px(i)},${py(v)}`).join(' ');
        return (
          <g key={si}>
            {!s.dashed && (
              <polygon points={`${padL},${py(0)} ${pts} ${px(s.data.length - 1)},${py(0)}`} fill={`url(#${gid}-g${si})`} />
            )}
            <polyline
              points={pts} fill="none" stroke={s.color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
              strokeDasharray={s.dashed ? '5 4' : undefined}
              style={{ transition: 'all 0.7s ease' }}
            />
            {s.data.map((v, i) => (
              <circle key={i} cx={px(i)} cy={py(v)} r="2.5" fill="#fff" stroke={s.color} strokeWidth="1.5" style={{ transition: 'cy 0.7s ease' }} />
            ))}
          </g>
        );
      })}
      {xLabels.map((l, i) => (
        <text key={i} x={px(i)} y={H - 8} textAnchor="middle" fontSize="9" fill="#8492ab" fontFamily="IBM Plex Mono">
          {l}
        </text>
      ))}
    </svg>
  );
}

export function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-500">
      <span className="w-2 h-2 rounded-full" style={{ background: color }} />
      {label}
    </span>
  );
}

export function RiskGauge({ value, size = 210 }: { value: number; size?: number }) {
  const c = riskColor(value);
  const r = 54;
  const cx = 70;
  const cy = 72;
  const len = Math.PI * r;
  const clamped = Math.min(100, Math.max(0, value));
  const d = `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`;
  const angle = Math.PI - (clamped / 100) * Math.PI;
  const ex = cx + Math.cos(angle) * r;
  const ey = cy - Math.sin(angle) * r;

  return (
    <div className="relative mx-auto" style={{ width: size }}>
      <svg viewBox="0 0 140 84" className="w-full overflow-visible">
        <path d={d} fill="none" stroke="#efe8d8" strokeWidth="11" strokeLinecap="round" />
        <path
          d={d}
          fill="none"
          stroke={c}
          strokeWidth="11"
          strokeLinecap="round"
          strokeDasharray={`${(clamped / 100) * len} ${len}`}
          style={{ transition: 'stroke-dasharray 1s cubic-bezier(0.16,1,0.3,1), stroke 0.5s' }}
        />
        <circle cx={ex} cy={ey} r="1.9" fill="#fffdf7" stroke={c} strokeWidth="1" style={{ transition: 'cx 1s, cy 1s' }} />
      </svg>
      <div className="pointer-events-none absolute inset-x-0 bottom-2 text-center">
        <div className="font-editorial text-[46px] leading-none" style={{ color: c }}>
          {value.toFixed(1)}
        </div>
        <div className="mt-1 font-mono text-[8.5px] uppercase tracking-[0.24em] text-ink-400">index / 100</div>
      </div>
    </div>
  );
}

import { type ReactNode } from 'react';

export function riskColor(v: number): string {
  if (v >= 75) return '#dc2626';
  if (v >= 50) return '#f97316';
  if (v >= 25) return '#eab308';
  return '#16a34a';
}

export function riskLabel(v: number): string {
  if (v >= 75) return 'Critical';
  if (v >= 50) return 'High';
  if (v >= 25) return 'Moderate';
  return 'Low';
}

export function fmt(n: number): string {
  if (n >= 10000000) return `${(n / 10000000).toFixed(2)} Cr`;
  if (n >= 100000) return `${(n / 100000).toFixed(1)} L`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return n.toFixed(0);
}

export function Panel({
  title,
  subtitle,
  right,
  children,
  className = '',
  tag,
}: {
  title: string;
  subtitle?: string;
  right?: ReactNode;
  children: ReactNode;
  className?: string;
  tag?: string;
}) {
  return (
    <section className={`rounded-xl2 bg-[#fffefa] shadow-panel border border-[#e9e2d4] flex flex-col ${className}`}>
      <header className="flex items-start justify-between gap-4 px-5 pt-4 pb-3 border-b border-ink-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-editorial text-[19px] tracking-tight text-ink-900">{title}</h3>
            {tag && (
              <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-pulse-50 text-pulse-700 border border-pulse-100">
                {tag}
              </span>
            )}
          </div>
          {subtitle && <p className="text-[12px] text-ink-400 mt-0.5">{subtitle}</p>}
        </div>
        {right && <div className="shrink-0">{right}</div>}
      </header>
      <div className="flex-1 min-h-0">{children}</div>
    </section>
  );
}

export function RiskBadge({ value, label }: { value: number; label?: string }) {
  const c = riskColor(value);
  return (
    <div className="flex items-center gap-2">
      <div className="relative w-9 h-9">
        <svg viewBox="0 0 36 36" className="w-9 h-9 -rotate-90">
          <circle cx="18" cy="18" r="15.5" fill="none" stroke="#eceef2" strokeWidth="4" />
          <circle
            cx="18" cy="18" r="15.5" fill="none"
            stroke={c} strokeWidth="4" strokeLinecap="round"
            strokeDasharray={`${(value / 100) * 97.4} 97.4`}
            style={{ transition: 'stroke-dasharray 0.7s cubic-bezier(0.16,1,0.3,1), stroke 0.5s' }}
          />
        </svg>
        <span className="absolute inset-0 flex items-center justify-center font-mono text-[10px] font-600 text-ink-700">
          {Math.round(value)}
        </span>
      </div>
      {label && (
        <div className="leading-tight">
          <div className="text-[12px] font-600" style={{ color: c }}>{label}</div>
          <div className="text-[10px] text-ink-400 font-mono">RISK</div>
        </div>
      )}
    </div>
  );
}

export function Metric({
  label,
  value,
  unit,
  delta,
  deltaGood,
}: {
  label: string;
  value: string;
  unit?: string;
  delta?: string;
  deltaGood?: boolean;
}) {
  return (
    <div className="rounded-lg bg-ink-50 border border-ink-100 px-4 py-3">
      <div className="text-[10px] font-mono uppercase tracking-wider text-ink-400">{label}</div>
      <div className="mt-1 flex items-baseline gap-1">
        <span className="font-display text-2xl font-700 text-ink-900">{value}</span>
        {unit && <span className="text-[12px] text-ink-400 font-500">{unit}</span>}
      </div>
      {delta && (
        <div className={`text-[11px] font-600 mt-0.5 ${deltaGood === true ? 'text-jade-600' : deltaGood === false ? 'text-rosex-600' : 'text-ink-400'}`}>
          {delta}
        </div>
      )}
    </div>
  );
}

export function LiveDot({ label, tone = 'live' }: { label: string; tone?: 'live' | 'connecting' | 'local' }) {
  const text = tone === 'live' ? 'text-jade-700' : tone === 'connecting' ? 'text-amberx-700' : 'text-ink-500';
  const ping = tone === 'live' ? 'bg-jade-400' : tone === 'connecting' ? 'bg-amberx-400' : 'bg-ink-300';
  const core = tone === 'live' ? 'bg-jade-500' : tone === 'connecting' ? 'bg-amberx-500' : 'bg-ink-400';
  return (
    <span className={`inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider ${text}`}>
      <span className="relative flex h-2 w-2">
        {tone !== 'local' && <span className={`absolute inline-flex h-full w-full rounded-full ${ping} opacity-75 animate-ping`} />}
        <span className={`relative inline-flex h-2 w-2 rounded-full ${core}`} />
      </span>
      {label}
    </span>
  );
}

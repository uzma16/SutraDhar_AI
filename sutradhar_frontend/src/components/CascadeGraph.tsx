import { useState } from 'react';
import { DOMAINS, type NodeStress } from '@/data/model';

const AXES: NodeStress['domain'][] = ['heat', 'power', 'water', 'transit', 'health'];
const AXIS_LABELS: Record<NodeStress['domain'], string> = {
  heat: 'Heat',
  power: 'Electricity',
  water: 'Water supply',
  transit: 'Transportation',
  health: 'Healthcare',
};
const TARGETS: Record<NodeStress['domain'], number> = {
  heat: 44,
  power: 40,
  water: 36,
  transit: 38,
  health: 34,
};

function pointFor(index: number, value: number, cx: number, cy: number, radius: number): [number, number] {
  const angle = -Math.PI / 2 + (index / AXES.length) * Math.PI * 2;
  const distance = radius * (value / 100);
  return [cx + Math.cos(angle) * distance, cy + Math.sin(angle) * distance];
}

function pointsFor(values: Record<NodeStress['domain'], number>, cx: number, cy: number, radius: number): string {
  return AXES.map((domain, index) => pointFor(index, values[domain], cx, cy, radius).join(',')).join(' ');
}

function axisPoint(index: number, radius: number, cx: number, cy: number): [number, number] {
  return pointFor(index, 100, cx, cy, radius);
}

export function CascadeGraph({
  stress,
  selected,
  onSelect,
  height = 420,
}: {
  stress: Record<NodeStress['domain'], number>;
  selected: NodeStress['domain'] | null;
  onSelect: (d: NodeStress['domain'] | null) => void;
  height?: number;
}) {
  const [hover, setHover] = useState<NodeStress['domain'] | null>(null);
  const active = selected ?? hover;
  const cx = 220;
  const cy = 195;
  const radius = 125;
  const targetPoints = pointsFor(TARGETS, cx, cy, radius);
  const currentPoints = pointsFor(stress, cx, cy, radius);

  return (
    <div className="relative w-full overflow-hidden rounded-xl2 border border-[#e9e2d4] bg-[#fbfaf5]" style={{ height }}>
      <div className="absolute inset-0 opacity-70" style={{ backgroundImage: 'radial-gradient(#d9e1d8 0.7px, transparent 0.7px)', backgroundSize: '18px 18px' }} />
      <div className="relative h-full flex flex-col md:flex-row items-center justify-center gap-3 px-3 py-3">
        <div className="relative h-full w-full md:w-[62%] max-w-[560px] min-h-[285px]">
          <svg viewBox="0 0 440 390" className="absolute inset-0 w-full h-full overflow-visible" preserveAspectRatio="xMidYMid meet">
            <defs>
              <filter id="radar-shadow" x="-30%" y="-30%" width="160%" height="160%">
                <feDropShadow dx="0" dy="5" stdDeviation="5" floodColor="#124b36" floodOpacity="0.13" />
              </filter>
              <linearGradient id="target-fill" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#d4a24c" stopOpacity="0.22" />
                <stop offset="100%" stopColor="#e8d1a0" stopOpacity="0.42" />
              </linearGradient>
              <linearGradient id="current-fill" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#0d6a4c" stopOpacity="0.72" />
                <stop offset="100%" stopColor="#70a387" stopOpacity="0.5" />
              </linearGradient>
            </defs>

            {/* concentric radar scale */}
            {[20, 40, 60, 80, 100].map((level) => (
              <polygon
                key={level}
                points={AXES.map((_, index) => axisPoint(index, radius * (level / 100), cx, cy).join(',')).join(' ')}
                fill="none"
                stroke="#d9d3c5"
                strokeWidth={level === 100 ? 1.1 : 0.7}
                strokeDasharray={level === 100 ? undefined : '2 3'}
              />
            ))}

            {/* axis spokes */}
            {AXES.map((domain, index) => {
              const [x, y] = axisPoint(index, radius, cx, cy);
              return <line key={domain} x1={cx} y1={cy} x2={x} y2={y} stroke="#d9d3c5" strokeWidth="0.8" />;
            })}

            {/* target and live shapes */}
            <polygon points={targetPoints} fill="url(#target-fill)" stroke="#c8943f" strokeWidth="1.5" strokeLinejoin="round" filter="url(#radar-shadow)" style={{ transition: 'all 0.7s ease' }} />
            <polygon points={currentPoints} fill="url(#current-fill)" stroke="#0d6a4c" strokeWidth="2" strokeLinejoin="round" style={{ transition: 'all 0.7s cubic-bezier(0.16,1,0.3,1)' }} />

            {/* live points + labels */}
            {AXES.map((domain, index) => {
              const [x, y] = pointFor(index, stress[domain], cx, cy, radius);
              const [lx, ly] = axisPoint(index, radius + 30, cx, cy);
              const anchor = lx < cx - 10 ? 'end' : lx > cx + 10 ? 'start' : 'middle';
              const isActive = active === domain;
              return (
                <g
                  key={domain}
                  onClick={() => onSelect(selected === domain ? null : domain)}
                  onMouseEnter={() => setHover(domain)}
                  onMouseLeave={() => setHover(null)}
                  style={{ cursor: 'pointer' }}
                >
                  <circle cx={x} cy={y} r={isActive ? 6 : 4} fill="#fbfaf5" stroke="#0d6a4c" strokeWidth="2" style={{ transition: 'r 0.2s' }} />
                  <circle cx={x} cy={y} r="2" fill="#0d6a4c" />
                  <text x={lx} y={ly - 2} textAnchor={anchor} fill={isActive ? '#0d6a4c' : '#173c2d'} fontFamily="Space Grotesk" fontSize="11" fontWeight={isActive ? '700' : '500'}>
                    {AXIS_LABELS[domain]}
                  </text>
                  <text x={lx} y={ly + 12} textAnchor={anchor} fill="#c8943f" fontFamily="IBM Plex Mono" fontSize="9">
                    {Math.round(stress[domain])} / 100
                  </text>
                </g>
              );
            })}

            {/* scale labels */}
            {[20, 40, 60, 80, 100].map((level) => (
              <text key={level} x={cx + 5} y={cy - radius * (level / 100) + 3} fill="#a19a8c" fontFamily="IBM Plex Mono" fontSize="8">
                {level}
              </text>
            ))}
          </svg>
        </div>

        <div className="relative z-10 w-full md:w-[34%] max-w-[240px] md:mr-2">
          <div className="rounded-xl bg-white/80 border border-[#e9e2d4] p-4 shadow-[0_8px_24px_-18px_rgba(18,75,54,0.4)] backdrop-blur-sm">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-mono text-[9px] uppercase tracking-[0.2em] text-[#8d887b]">System profile</div>
                <div className="font-display text-[22px] text-[#103d2c] mt-1">Cascade pressure</div>
              </div>
              <div className="w-9 h-9 rounded-full border border-[#cfe1d5] bg-[#eaf4ed] flex items-center justify-center">
                <span className="w-2.5 h-2.5 rounded-full bg-[#0d6a4c] animate-pulse" />
              </div>
            </div>
            <p className="text-[11px] leading-relaxed text-[#6f756c] mt-2">
              A five-domain view of how the current heat event is loading interdependent city systems.
            </p>
            <div className="mt-4 space-y-2">
              {AXES.map((domain) => {
                const value = stress[domain];
                const isActive = active === domain;
                return (
                  <button
                    key={domain}
                    onClick={() => onSelect(selected === domain ? null : domain)}
                    className={`w-full flex items-center gap-2 rounded-lg px-2 py-1.5 text-left transition-colors ${isActive ? 'bg-[#edf6ef]' : 'hover:bg-[#f4f2eb]'}`}
                  >
                    <span className="w-2 h-2 rounded-full" style={{ background: DOMAINS[domain].color }} />
                    <span className="flex-1 text-[11px] text-[#355346]">{AXIS_LABELS[domain]}</span>
                    <span className="font-mono text-[10px] font-600 text-[#0d6a4c]">{Math.round(value)}</span>
                  </button>
                );
              })}
            </div>
            <div className="mt-4 pt-3 border-t border-[#eee9df] flex items-center gap-4 text-[10px] text-[#7b8177]">
              <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-sm bg-[#0d6a4c]" /> Current</span>
              <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-sm bg-[#d4a24c]" /> Target</span>
            </div>
          </div>
          <div className="mt-2 px-1 text-[10px] text-[#a19a8c] font-mono text-center">CLICK A DOMAIN TO INSPECT</div>
        </div>
      </div>

      {active && (
        <div className="absolute left-3 top-3 rounded-full bg-[#103d2c] text-white px-3 py-1.5 shadow-lg animate-fade-in">
          <span className="font-mono text-[10px]">{AXIS_LABELS[active].toUpperCase()} · {DOMAINS[active].desc}</span>
        </div>
      )}
    </div>
  );
}

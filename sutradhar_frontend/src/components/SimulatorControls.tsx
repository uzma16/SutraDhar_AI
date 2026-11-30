import { DEFAULT_SCENARIO, type ScenarioParams } from '@/data/model';

function Slider({
  label,
  value,
  min,
  max,
  unit,
  onChange,
  color = '#1f768b',
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  unit: string;
  onChange: (v: number) => void;
  color?: string;
}) {
  const pct = ((value - min) / (max - min)) * 100;
  return (
    <div>
      <div className="flex items-baseline justify-between mb-1.5">
        <label className="text-[12px] font-600 text-ink-700">{label}</label>
        <span className="font-mono text-[13px] font-600" style={{ color }}>
          {value}{unit}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full h-1.5 rounded-full appearance-none cursor-pointer
          [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-4 [&::-webkit-slider-thumb]:h-4
          [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-white [&::-webkit-slider-thumb]:border-2
          [&::-webkit-slider-thumb]:shadow-md [&::-webkit-slider-thumb]:transition-transform
          [&::-webkit-slider-thumb]:hover:scale-125 [&::-moz-range-thumb]:w-4 [&::-moz-range-thumb]:h-4
          [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:bg-white [&::-moz-range-thumb]:border-2"
        style={{
          background: `linear-gradient(90deg, ${color} ${pct}%, #d5d9e2 ${pct}%)`,
          // @ts-expect-error css var for thumb border color
          '--tw-ring-color': color,
          borderColor: color,
        }}
      />
    </div>
  );
}

export function SimulatorControls({
  params,
  onChange,
}: {
  params: ScenarioParams;
  onChange: (p: ScenarioParams) => void;
}) {
  return (
    <div className="space-y-4">
      <Slider label="Peak temperature" value={params.temperature} min={36} max={52} unit="°C" onChange={(v) => onChange({ ...params, temperature: v })} color="#fb5e0e" />
      <Slider label="Heatwave duration" value={params.duration} min={1} max={14} unit=" days" onChange={(v) => onChange({ ...params, duration: v })} color="#d97706" />
      <Slider label="Grid disruption level" value={params.gridDisruption} min={0} max={100} unit="%" onChange={(v) => onChange({ ...params, gridDisruption: v })} color="#e11d48" />
      <Slider label="Water system disruption" value={params.waterDisruption} min={0} max={100} unit="%" onChange={(v) => onChange({ ...params, waterDisruption: v })} color="#1f768b" />
      <Slider label="Transit disruption" value={params.transitDisruption} min={0} max={100} unit="%" onChange={(v) => onChange({ ...params, transitDisruption: v })} color="#4f5b73" />
      <button
        onClick={() => onChange(DEFAULT_SCENARIO)}
        className="w-full py-2 rounded-lg border border-ink-200 text-[12px] font-600 text-ink-600 hover:bg-ink-50 hover:border-ink-300 transition-all"
      >
        Reset to baseline scenario
      </button>
    </div>
  );
}

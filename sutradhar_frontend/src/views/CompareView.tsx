import { useMemo, useState } from 'react';
import { Panel, fmt, riskColor } from '@/components/ui';
import { LineChart, BarRow, LegendDot } from '@/components/charts';
import { CityMap } from '@/components/CityMap';
import { INTERVENTIONS, withInterventions, type Facility, type SimulationResult, type ScenarioParams } from '@/data/model';
import type { BasemapTiles } from '@/data/live';
import { ArrowRight, TrendingDown, Users, Droplets, Zap, Bus, IndianRupee } from 'lucide-react';

export function CompareView({
  params,
  before,
  facilities,
  basemap,
  applied,
}: {
  params: ScenarioParams;
  before: SimulationResult;
  facilities: Facility[];
  basemap?: BasemapTiles | null;
  applied: string[];
}) {
  const [visibleTypes, setVisibleTypes] = useState<Record<Facility['type'], boolean>>({
    hospital: true, substation: true, water: true, cooling: true,
  });
  const toggleType = (t: Facility['type']) => setVisibleTypes((v) => ({ ...v, [t]: !v[t] }));

  const selected = INTERVENTIONS.filter((i) => applied.includes(i.id));
  const after = useMemo(() => withInterventions(before, selected), [before, selected]);

  const days = ['D1', 'D2', 'D3', 'D4', 'D5'];
  const ramp = (b: number, i: number) => Math.min(100, b * (0.55 + i * 0.16));
  const beforeSeries = days.map((_, i) => Math.round(ramp(before.hospitalSurge, i)));
  const afterSeries = days.map((_, i) => Math.round(ramp(after.hospitalSurge, i)));

  const metrics: { label: string; icon: typeof Users; b: string; a: string; better: boolean }[] = [
    { label: 'Affected population', icon: Users, b: fmt(before.affectedPopulation), a: fmt(after.affectedPopulation), better: true },
    { label: 'Vulnerable affected', icon: Users, b: fmt(before.vulnerableAffected), a: fmt(after.vulnerableAffected), better: true },
    { label: 'Hospital surge', icon: TrendingDown, b: `+${before.hospitalSurge.toFixed(0)}%`, a: `+${after.hospitalSurge.toFixed(0)}%`, better: true },
    { label: 'Outage hours/day', icon: Zap, b: before.powerOutageHours.toFixed(1), a: after.powerOutageHours.toFixed(1), better: true },
    { label: 'Water interruption', icon: Droplets, b: `${before.waterInterruption.toFixed(0)}%`, a: `${after.waterInterruption.toFixed(0)}%`, better: true },
    { label: 'Transit reliability', icon: Bus, b: `${before.transitReliability.toFixed(0)}%`, a: `${after.transitReliability.toFixed(0)}%`, better: true },
    { label: 'Economic loss', icon: IndianRupee, b: `₹${before.economicLoss.toFixed(1)}Cr`, a: `₹${after.economicLoss.toFixed(1)}Cr`, better: true },
  ];

  return (
    <div className="flex flex-col gap-4">
      {/* header strip */}
      <div className="rounded-xl2 bg-white shadow-panel border border-ink-100 p-4 flex flex-col md:flex-row items-stretch md:items-center gap-3">
        <div className="flex-1 rounded-lg bg-rosex-50 border border-rosex-100 p-3">
          <div className="font-mono text-[10px] uppercase tracking-wider text-rosex-600">Scenario A — before interventions</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-display text-2xl font-800" style={{ color: riskColor(before.riskIndex) }}>{before.riskIndex.toFixed(1)}</span>
            <span className="text-[11px] text-ink-500 font-mono">{params.temperature}°C · {params.duration}d · no plan</span>
          </div>
        </div>
        <ArrowRight className="w-5 h-5 text-ink-300 rotate-90 md:rotate-0 self-center" />
        <div className="flex-1 rounded-lg bg-jade-50 border border-jade-100 p-3">
          <div className="font-mono text-[10px] uppercase tracking-wider text-jade-700">Scenario B — with {applied.length} interventions</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-display text-2xl font-800" style={{ color: riskColor(after.riskIndex) }}>{after.riskIndex.toFixed(1)}</span>
            <span className="text-[11px] text-ink-500 font-mono">
              {applied.length ? `same hazard · plan applied` : 'no plan selected yet — visit AI Planner'}
            </span>
          </div>
        </div>
        <div className="rounded-lg bg-pulse-50 border border-pulse-100 p-3 md:w-44 text-center">
          <div className="font-mono text-[10px] uppercase tracking-wider text-pulse-700">Risk delta</div>
          <div className="font-display text-2xl font-800 text-pulse-700">
            {before.riskIndex - after.riskIndex >= 0 ? '−' : '+'}{Math.abs(before.riskIndex - after.riskIndex).toFixed(1)}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-3">
        {metrics.map((m) => (
          <div key={m.label} className="rounded-xl2 bg-white shadow-panel border border-ink-100 p-3.5 hover:-translate-y-0.5 transition-transform">
            <div className="flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-wider text-ink-400">
              <m.icon className="w-3 h-3" /> {m.label}
            </div>
            <div className="mt-1.5 flex items-center gap-2 text-[12px]">
              <span className="text-ink-400 line-through decoration-rosex-300">{m.b}</span>
              <ArrowRight className="w-3 h-3 text-ink-300" />
              <span className="font-700 font-display text-ink-900">{m.a}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Panel title="Side-by-side Ward Risk" tag="TWIN COMPARE" subtitle="Left: before plan · Right: after interventions">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 p-3">
            <div className="h-[340px] rounded-lg overflow-hidden border border-ink-100">
              <CityMap impacts={before.wards} facilities={facilities} basemap={basemap} visibleTypes={visibleTypes} onToggleType={toggleType} compact />
            </div>
            <div className="h-[340px] rounded-lg overflow-hidden border border-jade-200">
              <CityMap impacts={after.wards} facilities={facilities} basemap={basemap} visibleTypes={visibleTypes} onToggleType={toggleType} compact />
            </div>
          </div>
        </Panel>

        <div className="flex flex-col gap-4">
          <Panel title="Surge Trajectory Comparison" tag="5-DAY" subtitle="Hospital surge before vs after the response plan">
            <div className="p-3">
              <LineChart
                xLabels={days} yLabel="surge %"
                series={[
                  { name: 'Before', color: '#be123c', data: beforeSeries },
                  { name: 'After', color: '#19ae70', data: afterSeries },
                ]}
                height={200}
              />
              <div className="flex gap-4 px-3 pb-2">
                <LegendDot color="#be123c" label="Before plan" />
                <LegendDot color="#19ae70" label="After plan" />
              </div>
            </div>
          </Panel>

          <Panel title="Domain Stress Shift" tag="CASCADE DELTA">
            <div className="p-4 space-y-2.5">
              {(Object.keys(before.nodeStress) as (keyof typeof before.nodeStress)[]).map((d) => {
                const b = before.nodeStress[d];
                const a = after.nodeStress[d];
                return (
                  <div key={d} className="grid grid-cols-[100px_1fr_90px] items-center gap-2">
                    <span className="text-[12px] font-600 text-ink-700 capitalize">{d === 'power' ? 'Electricity' : d}</span>
                    <div className="relative h-2.5 rounded-full bg-ink-100 overflow-hidden">
                      <div className="absolute h-full rounded-full bg-ink-300 opacity-50" style={{ width: `${b}%` }} />
                      <div className="absolute h-full rounded-full bg-jade-500 transition-all duration-700" style={{ width: `${a}%` }} />
                    </div>
                    <span className="font-mono text-[11px] text-right">
                      <span className="text-ink-400">{Math.round(b)} → </span>
                      <span className="text-jade-600 font-600">{Math.round(a)}</span>
                    </span>
                  </div>
                );
              })}
              <div className="pt-2 border-t border-ink-100 space-y-2">
                {[...before.wards].sort((x, y) => y.overall - x.overall).slice(0, 3).map((w) => {
                  const aw = after.wards.find((x) => x.ward.id === w.ward.id)!;
                  return <BarRow key={w.ward.id} label={`${w.ward.name} (after)`} value={Math.round(aw.overall)} color="#19ae70" />;
                })}
              </div>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

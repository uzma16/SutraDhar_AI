import { useState } from 'react';
import { CityMap } from '@/components/CityMap';
import { Panel, Metric, riskLabel, riskColor, fmt } from '@/components/ui';
import { RiskGauge } from '@/components/charts';
import { FACILITY_META, type Facility } from '@/data/model';
import type { SimulationResult } from '@/data/model';
import type { BasemapTiles } from '@/data/live';

export function TwinView({
  sim,
  facilities,
  basemap,
  cityLabel,
  center,
  sources,
}: {
  sim: SimulationResult;
  facilities: Facility[];
  basemap?: BasemapTiles | null;
  cityLabel?: string;
  center?: [number, number];
  sources?: string;
}) {
  const [visibleTypes, setVisibleTypes] = useState<Record<Facility['type'], boolean>>({
    hospital: true,
    substation: true,
    water: true,
    cooling: true,
  });

  const toggle = (t: Facility['type']) => setVisibleTypes((v) => ({ ...v, [t]: !v[t] }));
  const worst = [...sim.wards].sort((a, b) => b.overall - a.overall);

  const avg = (fn: (w: SimulationResult['wards'][number]) => number) =>
    sim.wards.length ? sim.wards.reduce((a, w) => a + fn(w), 0) / sim.wards.length : 0;

  const sectors = [
    { label: 'Heat', value: avg((w) => w.heatStress), color: '#d97706' },
    { label: 'Grid', value: avg((w) => w.outageRisk), color: '#b45309' },
    { label: 'Water', value: avg((w) => w.waterRisk), color: '#0e7490' },
    { label: 'Access', value: avg((w) => w.accessRisk), color: '#0d6a4c' },
  ];

  const counts = (Object.keys(visibleTypes) as Facility['type'][]).map((t) => ({
    type: t,
    n: facilities.filter((f) => f.type === t).length,
  }));

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1fr_340px] gap-4">
      <Panel
        title="City Digital Twin"
        subtitle="Interactive ward map — hover wards and facilities for detail"
        tag="LIVE TWIN"
        right={<span className="font-mono text-[10px] text-ink-400">{sim.wards.length} WARDS · {facilities.length} ASSETS</span>}
        className="min-h-[520px]"
      >
        <div className="p-3 h-[calc(100%-1rem)]">
          <CityMap
            impacts={sim.wards}
            facilities={facilities}
            basemap={basemap}
            visibleTypes={visibleTypes}
            onToggleType={toggle}
            cityLabel={cityLabel}
            center={center}
            sources={sources}
          />
        </div>
      </Panel>

      <div className="flex flex-col gap-4">
        <Panel title="City Risk Index" tag="COMPOSITE">
          <div className="px-5 pt-4 pb-4">
            <RiskGauge value={sim.riskIndex} />
            <div className="mt-1 text-center text-[11px] font-600 text-ink-600">{riskLabel(sim.riskIndex)} risk posture</div>
            <div className="mt-4 space-y-2.5">
              {sectors.map((s) => (
                <div key={s.label} className="flex items-center gap-2.5">
                  <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: s.color }} />
                  <span className="w-11 shrink-0 text-[10px] text-ink-500">{s.label}</span>
                  <div className="h-[5px] flex-1 overflow-hidden rounded-full bg-ink-100">
                    <div
                      className="h-full rounded-full transition-all duration-700 ease-out"
                      style={{ width: `${Math.min(100, s.value)}%`, background: s.color }}
                    />
                  </div>
                  <span className="w-6 text-right font-mono text-[9px] text-ink-700">{Math.round(s.value)}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2 border-t border-ink-100 px-5 py-4">
            <Metric label="Population affected" value={fmt(sim.affectedPopulation)} />
            <Metric label="Vulnerable hit" value={fmt(sim.vulnerableAffected)} />
          </div>
        </Panel>

        <Panel
          title="Ward Risk Ranking"
          tag="SIMULATED"
          right={<span className="font-mono text-[9px] text-ink-400">TOP 8 / {sim.wards.length}</span>}
        >
          <div className="space-y-2 px-4 py-3.5">
            {worst.slice(0, 8).map((w, i) => (
              <div key={w.ward.id} className="flex items-center gap-2.5">
                <span className="w-4 shrink-0 font-mono text-[9px] text-ink-300">{String(i + 1).padStart(2, '0')}</span>
                <span className="w-24 shrink-0 truncate font-editorial text-[12px] leading-tight text-ink-800">{w.ward.name}</span>
                <div className="h-[5px] flex-1 overflow-hidden rounded-full bg-ink-100">
                  <div
                    className="h-full rounded-full transition-all duration-700 ease-out"
                    style={{ width: `${Math.min(100, w.overall)}%`, background: riskColor(w.overall) }}
                  />
                </div>
                <span className="w-6 shrink-0 text-right font-mono text-[10px] font-600" style={{ color: riskColor(w.overall) }}>
                  {Math.round(w.overall)}
                </span>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Twin Assets" tag="INVENTORY">
          <div className="grid grid-cols-2 gap-2 p-4">
            {counts.map((c) => (
              <div key={c.type} className="flex items-center gap-2 rounded-lg border border-ink-100 bg-ink-50 px-3 py-2">
                <span className="h-2 w-2 shrink-0 rounded-[2px]" style={{ background: FACILITY_META[c.type].color }} />
                <span className="truncate text-[10.5px] text-ink-600">
                  {c.type === 'hospital' ? 'Hospitals' : c.type === 'substation' ? 'Substations' : c.type === 'water' ? 'Water plants' : 'Cooling centres'}
                </span>
                <span className="ml-auto font-mono text-[12px] font-600 text-ink-900">{c.n}</span>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}

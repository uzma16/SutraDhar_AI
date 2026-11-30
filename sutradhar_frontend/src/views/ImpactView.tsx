import { useState } from 'react';
import { Panel, Metric, RiskBadge, fmt, riskColor } from '@/components/ui';
import { BarRow, LineChart, LegendDot } from '@/components/charts';
import { CascadeGraph } from '@/components/CascadeGraph';
import { type NodeStress, type SimulationResult } from '@/data/model';

export function ImpactView({ sim }: { sim: SimulationResult }) {
  const [selectedNode, setSelectedNode] = useState<NodeStress['domain'] | null>(null);
  const worst = [...sim.wards].sort((a, b) => b.overall - a.overall).slice(0, 4);

  // 5-day impact trajectory
  const days = ['Day 1', 'Day 2', 'Day 3', 'Day 4', 'Day 5'];
  const ramp = (base: number, i: number) => Math.min(100, base * (0.55 + i * 0.16));
  const hospSeries = days.map((_, i) => Math.round(ramp(sim.hospitalSurge, i)));
  const waterSeries = days.map((_, i) => Math.round(ramp(sim.waterInterruption, i)));

  const disruptionRows: { label: string; value: number; unit: string }[] = [
    { label: 'Grid outage exposure', value: Math.round(sim.nodeStress.power), unit: '%' },
    { label: 'Water service loss', value: Math.round(sim.waterInterruption), unit: '%' },
    { label: 'Transit reliability drop', value: Math.round(100 - sim.transitReliability), unit: '%' },
    { label: 'Hospital surge load', value: Math.round(sim.hospitalSurge), unit: '%' },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <div className="rounded-xl2 bg-white shadow-panel border border-ink-100 p-4 flex items-center justify-between">
          <div>
            <div className="font-mono text-[10px] uppercase tracking-wider text-ink-400">Composite risk</div>
            <div className="font-display text-3xl font-800 mt-1" style={{ color: riskColor(sim.riskIndex) }}>{sim.riskIndex.toFixed(1)}</div>
          </div>
          <RiskBadge value={sim.riskIndex} />
        </div>
        <Metric label="Affected population" value={fmt(sim.affectedPopulation)} delta="under simulated stress" />
        <Metric label="Vulnerable population" value={fmt(sim.vulnerableAffected)} delta="elderly · infants · chronically ill" />
        <Metric label="Hospital surge" value={`+${sim.hospitalSurge.toFixed(0)}%`} delta="above baseline capacity" deltaGood={sim.hospitalSurge < 50} />
        <Metric label="Est. economic loss" value={`₹${sim.economicLoss.toFixed(1)}Cr`} delta="modelled estimate" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[1fr_1fr] gap-4">
        <Panel title="Service Disruption Levels" tag="LIVE MODEL" subtitle="Simulated service degradation under current scenario">
          <div className="p-5 space-y-4">
            {disruptionRows.map((r) => (
              <BarRow key={r.label} label={r.label} value={r.value} unit={r.unit} />
            ))}
            <div className="flex justify-between pt-2 border-t border-ink-100 text-[11px] text-ink-400 font-mono">
              <span>Avg power outage duration</span>
              <span>{sim.powerOutageHours.toFixed(1)} hrs/day</span>
            </div>
            <div className="flex justify-between text-[11px] text-ink-400 font-mono">
              <span>Households with water interruption</span>
              <span>{sim.waterInterruption.toFixed(0)}%</span>
            </div>
            <div className="flex justify-between text-[11px] text-ink-400 font-mono">
              <span>Transit reliability</span>
              <span>{sim.transitReliability.toFixed(0)}%</span>
            </div>
          </div>
        </Panel>

        <Panel title="Projected Surge Trajectory" tag="5-DAY OUTLOOK" subtitle="Healthcare and water stress ramp across the event window">
          <div className="p-3">
            <LineChart
              xLabels={days} yLabel="stress %"
              series={[
                { name: 'Hospital surge', color: '#e11d48', data: hospSeries },
                { name: 'Water interruption', color: '#2794a6', data: waterSeries },
              ]}
              height={230}
            />
            <div className="flex gap-4 px-3 pb-2">
              <LegendDot color="#e11d48" label="Hospital surge %" />
              <LegendDot color="#2794a6" label="Water interruption %" />
            </div>
          </div>
        </Panel>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[1fr_1fr] gap-4">
        <Panel title="System Stress Profile" tag="RADAR ENGINE" subtitle="Current pressure across interdependent city systems">
          <div className="p-3">
            <CascadeGraph stress={sim.nodeStress} selected={selectedNode} onSelect={setSelectedNode} height={330} />
          </div>
        </Panel>

        <Panel title="Ward Impact Cards" tag="TOP EXPOSURE" subtitle="Highest composite-risk wards under current simulation">
          <div className="p-4 grid grid-cols-1 sm:grid-cols-2 gap-3 content-start">
            {worst.map((w, i) => (
              <div
                key={w.ward.id}
                className="rounded-lg border border-ink-100 p-3.5 hover:shadow-panel transition-shadow animate-fade-up"
                style={{ animationDelay: `${i * 0.07}s` }}
              >
                <div className="flex items-center justify-between">
                  <span className="font-display text-[13px] font-700">{w.ward.name}</span>
                  <span className="font-mono text-[11px] font-600 px-2 py-0.5 rounded-full" style={{ color: riskColor(w.overall), background: `${riskColor(w.overall)}14` }}>
                    {Math.round(w.overall)}
                  </span>
                </div>
                <div className="mt-2.5 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] text-ink-500">
                  <span>Heat stress</span><span className="text-right font-mono text-ink-700">{Math.round(w.heatStress)}</span>
                  <span>Grid risk</span><span className="text-right font-mono text-ink-700">{Math.round(w.outageRisk)}</span>
                  <span>Water risk</span><span className="text-right font-mono text-ink-700">{Math.round(w.waterRisk)}</span>
                  <span>Access risk</span><span className="text-right font-mono text-ink-700">{Math.round(w.accessRisk)}</span>
                </div>
                <div className="mt-2.5 pt-2 border-t border-ink-100 flex justify-between text-[11px]">
                  <span className="text-ink-500">Vulnerable affected</span>
                  <span className="font-mono font-600 text-rosex-600">{w.affectedVulnerable.toLocaleString()}</span>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}

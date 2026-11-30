import { SimulatorControls } from '@/components/SimulatorControls';
import { CascadeGraph } from '@/components/CascadeGraph';
import { Panel, Metric, riskLabel, fmt, riskColor } from '@/components/ui';
import { LineChart, LegendDot } from '@/components/charts';
import { DEFAULT_SCENARIO, type ScenarioParams, type SimulationResult, type NodeStress } from '@/data/model';
import { useState } from 'react';

// Project 24h heat curve for the given peak temp
function heatCurve(peak: number): number[] {
  const hours = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22];
  return hours.map((h) => {
    const base = 29 + 4 * Math.sin(((h - 6) / 24) * Math.PI * 2);
    return Math.round((base + (peak - 33) * Math.max(0, Math.sin(((h - 5) / 14) * Math.PI))) * 10) / 10;
  });
}

export function SimulatorView({
  sim,
  params,
  onParams,
}: {
  sim: SimulationResult;
  params: ScenarioParams;
  onParams: (p: ScenarioParams) => void;
}) {
  const [selectedNode, setSelectedNode] = useState<NodeStress['domain'] | null>(null);

  const presets: { name: string; desc: string; p: ScenarioParams }[] = [
    { name: 'Mild event', desc: '38°C · 2 days', p: { ...DEFAULT_SCENARIO, temperature: 38, duration: 2, gridDisruption: 10, waterDisruption: 5, transitDisruption: 8 } },
    { name: 'Baseline', desc: '41°C · 4 days', p: DEFAULT_SCENARIO },
    { name: 'Severe', desc: '45°C · 7 days', p: { temperature: 45, duration: 7, gridDisruption: 55, waterDisruption: 40, transitDisruption: 45 } },
    { name: 'Black swan', desc: '50°C · 12 days', p: { temperature: 50, duration: 12, gridDisruption: 85, waterDisruption: 70, transitDisruption: 75 } },
  ];

  const nodeStress = Object.entries(sim.nodeStress) as [NodeStress['domain'], number][];

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[300px_1fr] gap-4">
      <div className="flex flex-col gap-4">
        <Panel title="Scenario Controls" tag="SIMULATOR" subtitle="Adjust hazard & disruption inputs">
          <div className="p-4">
            <SimulatorControls params={params} onChange={onParams} />
          </div>
        </Panel>

        <Panel title="Quick Presets" tag="TEMPLATES">
          <div className="p-3 grid grid-cols-2 gap-2">
            {presets.map((pr) => {
              const on = JSON.stringify(pr.p) === JSON.stringify(params);
              return (
                <button
                  key={pr.name}
                  onClick={() => onParams(pr.p)}
                  className={`text-left rounded-lg px-3 py-2.5 border transition-all duration-200 hover:-translate-y-0.5 ${
                    on ? 'border-pulse-500 bg-pulse-50 shadow-sm' : 'border-ink-100 bg-white hover:border-ink-200 hover:shadow-panel'
                  }`}
                >
                  <div className={`text-[12px] font-700 ${on ? 'text-pulse-700' : 'text-ink-800'}`}>{pr.name}</div>
                  <div className="font-mono text-[10px] text-ink-400 mt-0.5">{pr.desc}</div>
                </button>
              );
            })}
          </div>
        </Panel>
      </div>

      <div className="flex flex-col gap-4">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Metric label="Risk index" value={sim.riskIndex.toFixed(1)} unit="/100" delta={riskLabel(sim.riskIndex)} />
          <Metric label="Population affected" value={fmt(sim.affectedPopulation)} delta="simulated exposure" />
          <Metric label="Power outage" value={sim.powerOutageHours.toFixed(1)} unit="hrs avg" delta={`grid stress ${Math.round(sim.nodeStress.power)}`} deltaGood={sim.nodeStress.power < 50} />
          <Metric label="Economic loss" value={`₹${sim.economicLoss.toFixed(1)}Cr`} delta="per event window" />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-[1fr_1fr] gap-4">
          <Panel title="Projected 24h Temperature Curve" tag={`PEAK ${params.temperature}°C`}>
            <div className="p-3">
              <LineChart
                xLabels={['00', '04', '08', '12', '16', '20', '00']}
                yLabel="°C"
                series={[
                  { name: 'Scenario', color: '#fb5e0e', data: heatCurve(params.temperature) },
                  { name: 'Normal', color: '#2794a6', data: heatCurve(36), dashed: true },
                ]}
                height={200}
              />
              <div className="flex gap-4 px-3 pb-2">
                <LegendDot color="#fb5e0e" label="Scenario peak" />
                <LegendDot color="#2794a6" label="Seasonal normal" />
              </div>
            </div>
          </Panel>

          <Panel title="Domain Stress Readout" tag="CASCADE INPUT">
            <div className="p-4 grid grid-cols-1 gap-2.5">
              {nodeStress.map(([d, v]) => (
                <div key={d} className="flex items-center gap-3">
                  <span className="w-24 text-[12px] font-600 text-ink-700">{d === 'power' ? 'Electricity' : d[0].toUpperCase() + d.slice(1)}</span>
                  <div className="flex-1 h-2.5 rounded-full bg-ink-100 overflow-hidden">
                    <div className="h-full rounded-full transition-all duration-700 ease-out" style={{ width: `${v}%`, background: riskColor(v) }} />
                  </div>
                  <span className="font-mono text-[12px] font-600 w-10 text-right" style={{ color: riskColor(v) }}>{Math.round(v)}</span>
                </div>
              ))}
            </div>
          </Panel>
        </div>

        <Panel
          title="Cascading System Profile"
          subtitle="Select a domain to inspect its pressure against the resilient operating target"
          tag="RADAR ENGINE"
        >
          <div className="p-3">
            <CascadeGraph stress={sim.nodeStress} selected={selectedNode} onSelect={setSelectedNode} height={400} />
          </div>
        </Panel>
      </div>
    </div>
  );
}

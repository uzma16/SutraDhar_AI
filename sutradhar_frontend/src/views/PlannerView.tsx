import { useMemo, useState } from 'react';
import { Panel, fmt, riskColor } from '@/components/ui';
import { BarRow } from '@/components/charts';
import { CityMap } from '@/components/CityMap';
import { INTERVENTIONS, DOMAINS, withInterventions, type Facility, type SimulationResult, type NodeStress } from '@/data/model';
import type { AiBrief, BasemapTiles } from '@/data/live';
import { Sparkles, ChevronDown, Clock, IndianRupee, MapPin, ShieldCheck, RotateCcw, Flame, PlugZap, Droplets, Bus, HeartPulse } from 'lucide-react';

const ICONS: Record<NodeStress['domain'], typeof Flame> = {
  heat: Flame,
  power: PlugZap,
  water: Droplets,
  transit: Bus,
  health: HeartPulse,
};

export function PlannerView({
  baseline,
  facilities,
  basemap,
  applied,
  onToggle,
  onApplyAll,
  onReset,
  aiBrief,
  aiLoading = false,
  onGenerateBrief,
}: {
  baseline: SimulationResult;
  facilities: Facility[];
  basemap?: BasemapTiles | null;
  applied: string[];
  onToggle: (id: string) => void;
  onApplyAll: () => void;
  onReset: () => void;
  aiBrief?: AiBrief | null;
  aiLoading?: boolean;
  onGenerateBrief?: () => Promise<AiBrief | null>;
}) {
  const [expanded, setExpanded] = useState<string | null>('AI-01');
  const [mapFilter, setMapFilter] = useState<Facility['type'] | null>(null);
  const [visibleTypes, setVisibleTypes] = useState<Record<Facility['type'], boolean>>({
    hospital: true, substation: true, water: true, cooling: true,
  });

  const selected = INTERVENTIONS.filter((i) => applied.includes(i.id));
  const after = useMemo(() => withInterventions(baseline, selected), [baseline, selected]);
  const avoided = baseline.vulnerableAffected - after.vulnerableAffected;

  const priorityWards = useMemo(
    () => [...after.wards].sort((a, b) => b.overall - a.overall).slice(0, 5),
    [after],
  );

  const totalCost = selected.reduce((a, i) => a + i.costCr, 0);
  const maxLead = selected.length ? Math.max(...selected.map((i) => i.leadTime)) : 0;

  const toggleType = (t: Facility['type']) => {
    if (mapFilter === t) { setMapFilter(null); setVisibleTypes({ hospital: true, substation: true, water: true, cooling: true }); }
    else { setMapFilter(t); setVisibleTypes({ hospital: t === 'hospital', substation: t === 'substation', water: t === 'water', cooling: t === 'cooling' }); }
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1fr_360px] gap-4">
      <div className="flex flex-col gap-4">
        {/* AI insight banner */}
        <div className="rounded-xl2 bg-ink-900 text-white p-5 shadow-panel-lg relative overflow-hidden">
          <div className="absolute inset-0 grid-bg-fine opacity-20" />
          <div className="relative flex items-start gap-4">
            <div className="w-10 h-10 rounded-lg bg-pulse-500/20 border border-pulse-400/40 flex items-center justify-center shrink-0">
              <Sparkles className="w-5 h-5 text-pulse-300 animate-float-y" />
            </div>
            <div className="flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="font-display text-[15px] font-700">Explainable AI — Situation Brief</h3>
                <span className="font-mono text-[9px] px-2 py-0.5 rounded-full bg-pulse-500/20 text-pulse-300 border border-pulse-400/30">
                  {aiBrief
                    ? aiBrief.source === 'GEMINI'
                      ? `GEMINI${aiBrief.model ? ` · ${aiBrief.model}` : ''} · LIVE`
                      : 'DETERMINISTIC FALLBACK · LIVE'
                    : 'LOCAL MODEL · NOT GENERATED'}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    void onGenerateBrief?.();
                  }}
                  disabled={aiLoading || !onGenerateBrief}
                  className="inline-flex items-center gap-1 font-mono text-[9px] px-2 py-0.5 rounded-full border border-pulse-400/30 bg-pulse-500/10 text-pulse-300 hover:bg-pulse-500/20 disabled:opacity-40 transition-colors"
                >
                  <Sparkles className={`w-3 h-3 ${aiLoading ? 'animate-blink' : ''}`} />
                  {aiLoading ? 'Generating…' : aiBrief ? 'Regenerate' : 'Generate live brief'}
                </button>
              </div>
              {aiBrief ? (
                <>
                  <p className="text-[13px] leading-relaxed text-ink-100 mt-2">{aiBrief.summary}</p>
                  {aiBrief.findings.length > 0 && (
                    <ul className="mt-2 space-y-1">
                      {aiBrief.findings.slice(0, 3).map((finding, i) => (
                        <li key={i} className="flex gap-1.5 text-[12px] leading-relaxed text-ink-100">
                          <span className="text-pulse-300">•</span>
                          {finding}
                        </li>
                      ))}
                    </ul>
                  )}
                </>
              ) : (
                <p className="text-[13px] leading-relaxed text-ink-100 mt-2">
                  At <span className="font-600 text-white">{baseline.params.temperature}°C for {baseline.params.duration} days</span>, the dominant cascade path is
                  <span className="font-600 text-ember-300"> heat → grid → healthcare</span>: thermal derating on transformers pushes outage risk to{' '}
                  <span className="font-600 text-white">{Math.round(baseline.nodeStress.power)}/100</span>, and hospital surge follows at{' '}
                  <span className="font-600 text-white">+{baseline.hospitalSurge.toFixed(0)}%</span>. Prioritising grid pre-cooling and hospital UPS autonomy
                  decouples the steepest dependency edge; {applied.length === 0 ? 'selecting the top three actions below' : 'the current selection'} is modelled to shield roughly{' '}
                  <span className="font-600 text-jade-300">{fmt(Math.max(0, avoided))} vulnerable residents</span>.
                </p>
              )}
              <p className="text-[10px] text-ink-400 font-mono mt-2">
                {aiBrief
                  ? `Source: ${aiBrief.source === 'GEMINI' ? 'Gemini' : 'deterministic fallback'} · generated ${new Date(aiBrief.updatedAt).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}`
                  : `Reasoning trace: ${baseline.wards.length} ward models × 5 domains × ${facilities.length} mapped assets · modelled simulation, not a forecast`}
              </p>
            </div>
          </div>
        </div>

        {/* Recommended interventions */}
        <Panel
          title="Recommended Interventions"
          tag="RANKED BY IMPACT"
          subtitle="Toggle actions to include them in the response plan"
          right={
            <div className="flex gap-2">
              <button onClick={onApplyAll} className="px-3 py-1.5 rounded-lg bg-pulse-600 text-white text-[11px] font-600 hover:bg-pulse-700 transition-colors">
                Select all
              </button>
              <button onClick={onReset} className="px-3 py-1.5 rounded-lg border border-ink-200 text-ink-600 text-[11px] font-600 hover:bg-ink-50 transition-colors flex items-center gap-1">
                <RotateCcw className="w-3 h-3" /> Clear
              </button>
            </div>
          }
        >
          <div className="p-3 space-y-2">
            {INTERVENTIONS.map((it, idx) => {
              const on = applied.includes(it.id);
              const Icon = ICONS[it.domain];
              const open = expanded === it.id;
              return (
                <div
                  key={it.id}
                  className={`rounded-lg border transition-all duration-200 ${on ? 'border-jade-300 bg-jade-50/60' : 'border-ink-100 bg-white hover:border-ink-200'}`}
                  style={{ animation: `fade-up 0.4s ease ${idx * 0.05}s both` }}
                >
                  <div className="flex items-center gap-3 p-3">
                    <button
                      onClick={() => onToggle(it.id)}
                      className={`w-5 h-5 rounded-md border-2 flex items-center justify-center transition-all shrink-0 ${on ? 'bg-jade-500 border-jade-500' : 'border-ink-200 hover:border-ink-300'}`}
                      aria-label={on ? 'Remove from plan' : 'Add to plan'}
                    >
                      {on && <ShieldCheck className="w-3.5 h-3.5 text-white" />}
                    </button>
                    <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ background: `${DOMAINS[it.domain].color}14` }}>
                      <Icon className="w-4 h-4" style={{ color: DOMAINS[it.domain].color }} />
                    </div>
                    <button className="flex-1 text-left min-w-0" onClick={() => setExpanded(open ? null : it.id)}>
                      <div className="flex items-center gap-2">
                        <span className="font-600 text-[13px] text-ink-900 truncate">{it.title}</span>
                        <span className="font-mono text-[9px] text-ink-400 shrink-0">{it.id}</span>
                      </div>
                      <div className="flex items-center gap-3 mt-0.5 text-[11px] text-ink-400">
                        <span className="flex items-center gap-1"><Clock className="w-3 h-3" />{it.leadTime}h to activate</span>
                        <span className="flex items-center gap-1"><IndianRupee className="w-3 h-3" />{it.costCr}Cr</span>
                        <span className="flex items-center gap-1" style={{ color: riskColor(Math.max(0, 100 - it.riskReduction * 8)) }}>
                          −{it.riskReduction} risk pts
                        </span>
                      </div>
                    </button>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="hidden sm:flex font-mono text-[10px] text-pulse-700 bg-pulse-50 border border-pulse-100 px-1.5 py-0.5 rounded">
                        {it.confidence}% conf.
                      </span>
                      <ChevronDown className={`w-4 h-4 text-ink-400 transition-transform duration-300 ${open ? 'rotate-180' : ''}`} />
                    </div>
                  </div>
                  {open && (
                    <div className="px-4 pb-3 pt-0 animate-fade-in">
                      <p className="text-[12px] text-ink-600 leading-relaxed">{it.description}</p>
                      <div className="mt-2 rounded-lg bg-ink-50 border border-ink-100 p-3">
                        <div className="text-[10px] font-mono uppercase tracking-wider text-pulse-700 mb-1">Why the model recommends this</div>
                        <p className="text-[11.5px] text-ink-600 leading-relaxed">{it.rationale}</p>
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <MapPin className="w-3 h-3 text-ink-400" />
                        {it.priorityAreas.map((w) => (
                          <span key={w} className="font-mono text-[10px] px-2 py-0.5 rounded-full bg-ember-50 text-ember-700 border border-ember-100">
                            {w}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </Panel>
      </div>

      {/* Right rail: plan summary + priority map */}
      <div className="flex flex-col gap-4">
        <Panel title="Response Plan Summary" tag={applied.length ? `${applied.length} ACTIONS` : 'EMPTY PLAN'}>
          <div className="p-4 space-y-3">
            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg bg-ink-50 border border-ink-100 py-2.5">
                <div className="font-mono text-[10px] text-ink-400">COST</div>
                <div className="font-display text-lg font-700">₹{totalCost.toFixed(1)}Cr</div>
              </div>
              <div className="rounded-lg bg-ink-50 border border-ink-100 py-2.5">
                <div className="font-mono text-[10px] text-ink-400">RISK CUT</div>
                <div className="font-display text-lg font-700 text-jade-600">−{(baseline.riskIndex - after.riskIndex).toFixed(1)}</div>
              </div>
              <div className="rounded-lg bg-ink-50 border border-ink-100 py-2.5">
                <div className="font-mono text-[10px] text-ink-400">READY IN</div>
                <div className="font-display text-lg font-700">{maxLead || '—'}h</div>
              </div>
            </div>
            <div className="space-y-2 pt-1">
              {(['baseline', 'after'] as const).map((k) => {
                const res = k === 'baseline' ? baseline : after;
                return (
                  <div key={k}>
                    <div className="flex justify-between text-[11px] mb-1">
                      <span className="text-ink-500">{k === 'baseline' ? 'Before plan' : 'After interventions'}</span>
                      <span className="font-mono font-600" style={{ color: riskColor(res.riskIndex) }}>{res.riskIndex.toFixed(1)}</span>
                    </div>
                    <div className="h-2 rounded-full bg-ink-100 overflow-hidden">
                      <div className="h-full rounded-full transition-all duration-700" style={{ width: `${res.riskIndex}%`, background: riskColor(res.riskIndex) }} />
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="pt-1 border-t border-ink-100 space-y-1.5 text-[11px] text-ink-500">
              <div className="flex justify-between"><span>Vulnerable residents shielded</span><span className="font-mono font-600 text-jade-600">{fmt(Math.max(0, avoided))}</span></div>
              <div className="flex justify-between"><span>Residual risk index</span><span className="font-mono font-600">{after.riskIndex.toFixed(1)}</span></div>
            </div>
          </div>
        </Panel>

        <Panel title="Priority Areas" tag="UNMET NEED" subtitle="Highest composite-risk wards under the current plan">
          <div className="p-4 space-y-2.5">
            {priorityWards.map((w) => (
              <BarRow
                key={w.ward.id}
                label={w.ward.zone ? `${w.ward.name} · ${w.ward.zone}` : w.ward.name}
                value={Math.round(w.overall)}
                max={100}
                color={riskColor(w.overall)}
              />
            ))}
          </div>
        </Panel>

        <Panel title="Priority Area Map" tag="ASSET VIEW" subtitle="Click a layer chip to isolate an asset class">
          <div className="p-3">
            <div className="h-[300px]">
              <CityMap impacts={after.wards} facilities={facilities} basemap={basemap} visibleTypes={visibleTypes} onToggleType={toggleType} compact />
            </div>
          </div>
        </Panel>
      </div>
    </div>
  );
}

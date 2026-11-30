import { useEffect, useMemo, useState } from 'react';
import {
  Radar, Activity, Flame, BarChart3, Sparkles, GitCompare, Thermometer, CloudSun, LogOut, MapPin, Network,
} from 'lucide-react';
import { DEFAULT_SCENARIO, FACILITIES, type ScenarioParams } from '@/data/model';
import { useLiveSimulation } from '@/data/live';
import { sutradharApi, type City } from '@/api/sutradhar';
import { endSession, loadSession, roleLabel, type Session } from '@/data/auth';
import { LoginView } from '@/views/LoginView';
import { TwinView } from '@/views/TwinView';
import { SimulatorView } from '@/views/SimulatorView';
import { ImpactView } from '@/views/ImpactView';
import { PlannerView } from '@/views/PlannerView';
import { CompareView } from '@/views/CompareView';
import { LiveDot, riskLabel } from '@/components/ui';
import { riskColor } from '@/components/ui';

type TabId = 'twin' | 'simulator' | 'impact' | 'planner' | 'compare';

const TABS: { id: TabId; label: string; icon: typeof Radar; desc: string }[] = [
  { id: 'twin', label: 'Digital Twin', icon: Radar, desc: 'Live city model' },
  { id: 'simulator', label: 'Heat Simulator', icon: Flame, desc: 'Scenario inputs & cascade' },
  { id: 'impact', label: 'Impact Analysis', icon: BarChart3, desc: 'Exposure & disruption' },
  { id: 'planner', label: 'AI Response Planner', icon: Sparkles, desc: 'Interventions & rationale' },
  { id: 'compare', label: 'What-if Compare', icon: GitCompare, desc: 'Before vs after' },
];

export default function App() {
  const [session, setSession] = useState<Session | null>(() => loadSession());

  if (!session) return <LoginView onSignedIn={setSession} />;

  return (
    <Dashboard
      session={session}
      onSignOut={() => {
        endSession();
        setSession(null);
      }}
    />
  );
}

function Dashboard({ session, onSignOut }: { session: Session; onSignOut: () => void }) {
  const [tab, setTab] = useState<TabId>(() => {
    const h = window.location.hash.replace('#', '');
    return TABS.some((t) => t.id === h) ? (h as TabId) : 'twin';
  });
  const selectTab = (id: TabId) => {
    setTab(id);
    window.history.replaceState(null, '', `#${id}`);
  };
  const [params, setParams] = useState<ScenarioParams>(DEFAULT_SCENARIO);
  const [applied, setApplied] = useState<string[]>([]);
  const [cities, setCities] = useState<City[]>([]);
  const [cityId, setCityId] = useState<number | null>(null);

  useEffect(() => {
    if (session.offline) return;
    let alive = true;
    sutradharApi
      .listCities()
      .then((payload) => {
        if (!alive) return;
        setCities(payload.results);
        setCityId((current) => current ?? payload.results[0]?.id ?? null);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [session.offline]);

  const live = useLiveSimulation(params, cityId);
  const sim = live.sim;
  const facilities = live.facilities ?? FACILITIES;
  const selectedCity = cities.find((c) => c.id === cityId) ?? null;
  const cityName = selectedCity?.name ?? live.city?.name ?? 'Chennai';
  const cityGroups = useMemo(() => {
    const groups = new Map<string, City[]>();
    for (const city of cities) {
      const key = city.state || city.country || 'Other';
      const list = groups.get(key) ?? [];
      list.push(city);
      groups.set(key, list);
    }
    return [...groups.entries()];
  }, [cities]);
  const initials = session.user
    ? session.user.username.replace(/^demo_/, '').slice(0, 2).toUpperCase()
    : 'OD';
  const statusLabel =
    live.mode === 'live'
      ? live.pending
        ? 'Syncing'
        : 'Backend live'
      : live.mode === 'connecting'
        ? 'Connecting'
        : 'Local demo';
  const statusTone: 'live' | 'connecting' | 'local' =
    live.mode === 'live' ? 'live' : live.mode === 'connecting' ? 'connecting' : 'local';
  const syncLabel = live.lastSync
    ? new Date(live.lastSync).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
    : null;

  const toggle = (id: string) => setApplied((a) => (a.includes(id) ? a.filter((x) => x !== id) : [...a, id]));
  const applyAll = () => setApplied(['AI-01', 'AI-02', 'AI-03', 'AI-04', 'AI-05', 'AI-06']);
  const resetPlan = () => setApplied([]);

  const activeTab = TABS.find((t) => t.id === tab)!;

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top command bar */}
      <header className="sticky top-0 z-40 glass border-b border-ink-100">
        <div className="mx-auto max-w-[1560px] px-4 lg:px-6 h-16 flex items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="relative w-10 h-10 rounded-xl bg-ink-900 flex items-center justify-center shadow-panel">
              <Network className="w-5 h-5 text-pulse-300" />
              <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-jade-500 border-2 border-white" />
            </div>
            <div className="leading-tight">
              <div className="font-display text-[17px] font-800 tracking-tight">
                SUTRADHAR <span className="text-gradient">AI</span>
              </div>
              <div className="font-mono text-[9px] uppercase tracking-[0.18em] text-ink-400">
                Cascading Crisis Intelligence · Smart Cities
              </div>
            </div>
          </div>

          <div className="hidden lg:flex items-center gap-2 ml-4 px-3 py-1.5 rounded-full bg-ember-50 border border-ember-200">
            <Thermometer className="w-3.5 h-3.5 text-ember-600" />
            <span className="font-mono text-[11px] font-600 text-ember-700">
              {params.temperature}°C · {params.duration}-day heatwave · {riskLabel(sim.riskIndex)}
            </span>
          </div>

          <div className="hidden md:flex items-center gap-2 ml-2 px-3 py-1.5 rounded-full bg-white/70 border border-ink-100">
            <MapPin className="w-3.5 h-3.5 text-ink-400" />
            <select
              value={cityId ?? ''}
              onChange={(event) => setCityId(Number(event.target.value))}
              disabled={cities.length < 2}
              title={
                cities.length < 2
                  ? 'Only Chennai is loaded. Run build_city_dataset, then seed_real_data --data, to add another city.'
                  : 'Switch city / state'
              }
              className="bg-transparent text-[11.5px] font-600 text-ink-700 outline-none disabled:cursor-default"
              aria-label="Select city"
            >
              {cityGroups.map(([state, group]) => (
                <optgroup key={state} label={state}>
                  {group.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </optgroup>
              ))}
              {cities.length === 0 && <option value="">{cityName}</option>}
            </select>
          </div>

          <div className="ml-auto flex items-center gap-4">
            <div className="hidden md:block text-right leading-tight">
              <div className="font-mono text-[9px] uppercase tracking-wider text-ink-400">City risk index</div>
              <div className="font-display text-lg font-800" style={{ color: riskColor(sim.riskIndex) }}>
                {sim.riskIndex.toFixed(1)} <span className="text-[11px] font-500 text-ink-400">/ 100</span>
              </div>
            </div>
            <button
              type="button"
              onClick={live.mode === 'local' ? live.retry : undefined}
              title={
                live.error ??
                (live.mode === 'local' ? 'Backend unreachable — click to retry' : 'Simulation served by the Django API')
              }
              className={live.mode === 'local' ? 'cursor-pointer' : 'cursor-default'}
            >
              <LiveDot label={statusLabel} tone={statusTone} />
            </button>

            <div className="flex items-center gap-2 pl-2 border-l border-ink-100">
              <div className="hidden sm:block text-right leading-tight">
                <div className="text-[11px] font-600 text-ink-800">{session.user?.username ?? 'Offline demo'}</div>
                <div className="font-mono text-[8px] uppercase tracking-[0.16em] text-ink-400">
                  {session.offline ? 'No API session' : roleLabel(session.user?.role)}
                </div>
              </div>
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-ink-900 text-[11px] font-800 text-pulse-200 border-2 border-white shadow-sm">
                {initials}
              </div>
              <button
                type="button"
                onClick={onSignOut}
                title="Sign out"
                aria-label="Sign out"
                className="flex h-8 w-8 items-center justify-center rounded-full text-ink-400 transition-colors hover:bg-ink-50 hover:text-ink-700"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        {/* Nav tabs */}
        <nav className="mx-auto max-w-[1560px] px-4 lg:px-6 flex gap-1 overflow-x-auto scrollbar-slim">
          {TABS.map((t) => {
            const on = tab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => selectTab(t.id)}
                className={`relative flex items-center gap-2 px-3.5 py-2.5 text-[13px] font-600 whitespace-nowrap transition-colors ${
                  on ? 'text-pulse-700' : 'text-ink-500 hover:text-ink-800'
                }`}
              >
                <t.icon className={`w-4 h-4 ${on ? '' : 'text-ink-400'}`} />
                {t.label}
                {on && (
                  <span className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-pulse-600 animate-fade-in" />
                )}
              </button>
            );
          })}
        </nav>
      </header>

      {/* Status strip */}
      <div className="bg-ink-900 text-white">
        <div className="mx-auto max-w-[1560px] px-4 lg:px-6 py-2 flex items-center gap-4 overflow-x-auto scrollbar-slim font-mono text-[10px] uppercase tracking-wider">
          <span className="flex items-center gap-1.5 text-ember-300 shrink-0">
            <Activity className="w-3 h-3 animate-blink" /> Extreme heat scenario active
          </span>
          <span className="text-ink-400 hidden sm:inline">Grid {Math.round(sim.nodeStress.power)}%</span>
          <span className="text-ink-400 hidden sm:inline">Water {Math.round(sim.nodeStress.water)}%</span>
          <span className="text-ink-400 hidden md:inline">Transit {Math.round(sim.nodeStress.transit)}%</span>
          <span className="text-ink-400 hidden md:inline">Health {Math.round(sim.nodeStress.health)}%</span>
          {live.weather?.available && live.weather.temperature !== undefined && (
            <span className="hidden lg:flex items-center gap-1 text-ink-300 shrink-0">
              <CloudSun className="w-3 h-3" />
              Open-Meteo {live.weather.temperature.toFixed(1)}°C
              {live.weather.humidity !== undefined ? ` · RH ${Math.round(live.weather.humidity)}%` : ''}
            </span>
          )}
          <span className="ml-auto text-ink-400 shrink-0 normal-case">{cityName} reference data · modelled simulation</span>
        </div>
      </div>

      {/* Main content */}
      <main className="flex-1 mx-auto w-full max-w-[1560px] px-4 lg:px-6 py-5">
        <div className="mb-4 flex items-end justify-between animate-fade-up">
          <div>
            <h1 className="font-editorial text-[30px] leading-tight tracking-tight">{activeTab.label}</h1>
            <p className="text-[13px] text-ink-400 mt-0.5">{activeTab.desc} · {cityName} Corporation · {sim.wards.length} wards</p>
          </div>
          <span className="hidden sm:inline font-mono text-[10px] text-ink-300 border border-ink-200 rounded-full px-3 py-1">
            {live.mode === 'live'
              ? `API v1 · ${syncLabel ? `SYNC ${syncLabel}` : 'SIMULATING'}`
              : live.mode === 'connecting'
                ? 'CONNECTING TO API…'
                : 'LOCAL MODEL · OFFLINE FALLBACK'}
          </span>
        </div>

        <div key={tab} className="animate-fade-up">
          {tab === 'twin' && (
            <TwinView
              sim={sim}
              facilities={facilities}
              basemap={live.basemap}
              cityLabel={cityName === 'Chennai' ? 'Greater Chennai · GCC wards' : `${cityName} · municipal wards`}
              center={[live.city?.longitude ?? selectedCity?.longitude ?? 80.2707, live.city?.latitude ?? selectedCity?.latitude ?? 13.0827]}
              sources={
                cityName === 'Chennai'
                  ? 'Boundaries DataMeet · Heat SUHII · Assets © OpenStreetMap'
                  : 'Boundaries LGD · Heat ERA5 · Assets © OpenStreetMap'
              }
            />
          )}
          {tab === 'simulator' && <SimulatorView sim={sim} params={params} onParams={setParams} />}
          {tab === 'impact' && <ImpactView sim={sim} />}
          {tab === 'planner' && (
            <PlannerView
              baseline={sim}
              applied={applied}
              onToggle={toggle}
              onApplyAll={applyAll}
              onReset={resetPlan}
              aiBrief={live.aiBrief}
              aiLoading={live.aiLoading}
              onGenerateBrief={live.generateAIBrief}
              facilities={facilities}
              basemap={live.basemap}
            />
          )}
          {tab === 'compare' && (
            <CompareView
              params={params}
              before={sim}
              applied={applied}
              facilities={facilities}
              basemap={live.basemap}
            />
          )}
        </div>
      </main>

      <footer className="border-t border-ink-100 bg-white/60">
        <div className="mx-auto max-w-[1560px] px-4 lg:px-6 py-3 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] text-ink-400">
          <span>SUTRADHAR AI — Cascading Crisis Intelligence Platform for Smart Cities</span>
          <span className="font-mono">
            {live.basemap ? 'Basemap © MapTiler · ' : ''}Boundaries GCC 2018 (DataMeet) · Heat &amp; vulnerability SUHII grid · Assets © OpenStreetMap contributors · Simulation outputs are modelled
          </span>
        </div>
      </footer>
    </div>
  );
}

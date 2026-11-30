import { useState, type FormEvent } from 'react';
import { ArrowRight, CloudOff, KeyRound, Network, ShieldCheck, UserRound } from 'lucide-react';
import { DEMO_ACCOUNTS, signIn, startOfflineSession, type Session } from '@/data/auth';

const PIPELINE = [
  'Select demo city',
  'View city digital twin',
  'Configure crisis scenario',
  'Run heatwave simulation',
  'Cascading impact engine',
  'Impact analysis',
  'Resource optimisation',
  'AI response planner',
  'Scenario comparison',
  'Decision support for authorities',
];

export function LoginView({ onSignedIn }: { onSignedIn: (session: Session) => void }) {
  const [username, setUsername] = useState(DEMO_ACCOUNTS[0].username);
  const [password, setPassword] = useState(DEMO_ACCOUNTS[0].password);
  const [active, setActive] = useState<string>(DEMO_ACCOUNTS[0].username);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const chooseAccount = (name: string) => {
    const account = DEMO_ACCOUNTS.find((a) => a.username === name);
    if (!account) return;
    setActive(account.username);
    setUsername(account.username);
    setPassword(account.password);
    setError(null);
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSignedIn(await signIn(username, password));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed. Check the backend is running.');
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-ink-50 grid lg:grid-cols-[1.05fr_0.95fr]">
      <aside className="relative hidden lg:flex flex-col justify-between overflow-hidden bg-ink-900 px-12 py-12 text-ink-50">
        <div className="absolute inset-0 grid-bg opacity-20" aria-hidden />
        <div className="relative">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl bg-white/10 border border-white/15 flex items-center justify-center">
              <Network className="w-5 h-5 text-pulse-300" />
            </div>
            <div className="leading-tight">
              <div className="font-display text-[19px] font-800 tracking-tight">
                SUTRADHAR <span className="text-pulse-300">AI</span>
              </div>
              <div className="font-mono text-[9px] uppercase tracking-[0.22em] text-ink-300">
                Cascading Crisis Intelligence · Smart Cities
              </div>
            </div>
          </div>

          <h1 className="mt-14 font-editorial text-[38px] leading-[1.12] text-white max-w-md">
            From a heatwave warning to a signed-off response plan.
          </h1>
          <p className="mt-4 max-w-md text-[13.5px] leading-relaxed text-ink-200">
            The authority console walks Chennai’s digital twin through scenario modelling, cascading
            impact analysis and resource optimisation — every step visible and auditable.
          </p>
        </div>

        <ol className="relative mt-12 space-y-2.5 border-l border-white/15 pl-5">
          {PIPELINE.map((step, index) => (
            <li key={step} className="relative text-[12px] text-ink-200">
              <span className="absolute -left-[27px] top-[5px] h-2 w-2 rounded-full bg-pulse-400/80" />
              <span className="font-mono text-[9px] text-ink-400 mr-2">{String(index + 1).padStart(2, '0')}</span>
              {step}
            </li>
          ))}
        </ol>

        <div className="relative mt-10 font-mono text-[9px] uppercase tracking-[0.18em] text-ink-400">
          Greater Chennai Corporation · 200 wards · GCC 2018 boundaries
        </div>
      </aside>

      <main className="flex items-center justify-center px-5 py-10 sm:px-10">
        <div className="w-full max-w-[440px]">
          <div className="lg:hidden flex items-center gap-3 mb-8">
            <div className="w-10 h-10 rounded-xl bg-ink-900 flex items-center justify-center">
              <Network className="w-5 h-5 text-pulse-300" />
            </div>
            <div className="font-display text-[17px] font-800 tracking-tight">
              SUTRADHAR <span className="text-gradient">AI</span>
            </div>
          </div>

          <h2 className="font-editorial text-[26px] leading-tight text-ink-900">Sign in to the authority console</h2>
          <p className="mt-1.5 text-[12.5px] text-ink-400">
            Choose a seeded role or enter your own credentials. Sessions use the backend JWT.
          </p>

          <div className="mt-6 grid grid-cols-2 gap-2">
            {DEMO_ACCOUNTS.map((account) => {
              const on = active === account.username;
              return (
                <button
                  key={account.username}
                  type="button"
                  onClick={() => chooseAccount(account.username)}
                  className={`rounded-xl border px-3 py-2.5 text-left transition-all ${
                    on
                      ? 'border-pulse-500 bg-pulse-50 shadow-[0_10px_24px_-18px_rgba(13,106,76,0.9)]'
                      : 'border-ink-200 bg-white hover:border-pulse-300 hover:bg-pulse-50/40'
                  }`}
                >
                  <div className="flex items-center gap-1.5">
                    <ShieldCheck className={`w-3.5 h-3.5 ${on ? 'text-pulse-700' : 'text-ink-400'}`} />
                    <span className={`text-[12px] font-600 ${on ? 'text-pulse-800' : 'text-ink-700'}`}>{account.label}</span>
                  </div>
                  <div className="mt-0.5 font-mono text-[9px] uppercase tracking-wider text-ink-400">{account.role}</div>
                  <div className="mt-1 text-[10px] leading-snug text-ink-400">{account.blurb}</div>
                </button>
              );
            })}
          </div>

          <form onSubmit={submit} className="mt-6 space-y-3">
            <label className="block">
              <span className="font-mono text-[9px] uppercase tracking-[0.18em] text-ink-400">Username</span>
              <div className="mt-1 flex items-center gap-2 rounded-xl border border-ink-200 bg-white px-3 py-2.5 focus-within:border-pulse-500">
                <UserRound className="w-4 h-4 text-ink-300" />
                <input
                  value={username}
                  onChange={(e) => {
                    setUsername(e.target.value);
                    setActive('');
                  }}
                  autoComplete="username"
                  className="w-full bg-transparent text-[13px] text-ink-800 outline-none"
                  placeholder="demo_authority"
                />
              </div>
            </label>
            <label className="block">
              <span className="font-mono text-[9px] uppercase tracking-[0.18em] text-ink-400">Password</span>
              <div className="mt-1 flex items-center gap-2 rounded-xl border border-ink-200 bg-white px-3 py-2.5 focus-within:border-pulse-500">
                <KeyRound className="w-4 h-4 text-ink-300" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    setActive('');
                  }}
                  autoComplete="current-password"
                  className="w-full bg-transparent text-[13px] text-ink-800 outline-none"
                  placeholder="••••••••"
                />
              </div>
            </label>

            {error && (
              <div className="rounded-xl border border-rosex-200 bg-rosex-50 px-3 py-2 text-[11.5px] text-rosex-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={busy || !username || !password}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-pulse-700 px-4 py-2.5 text-[13px] font-600 text-white transition-colors hover:bg-pulse-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {busy ? 'Signing in…' : 'Enter console'}
              {!busy && <ArrowRight className="w-4 h-4" />}
            </button>
          </form>

          <div className="mt-5 flex items-center justify-between gap-3 text-[10.5px] text-ink-400">
            <span>Seeded by <span className="font-mono">seed_real_data</span> · password from <span className="font-mono">VITE_DEMO_PASSWORD</span></span>
            <button
              type="button"
              onClick={() => onSignedIn(startOfflineSession())}
              className="flex shrink-0 items-center gap-1.5 rounded-full border border-ink-200 px-3 py-1.5 text-[10.5px] font-600 text-ink-500 transition-colors hover:border-ink-300 hover:text-ink-800"
            >
              <CloudOff className="w-3.5 h-3.5" />
              Offline demo
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}

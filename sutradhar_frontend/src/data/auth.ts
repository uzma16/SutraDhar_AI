import { sutradharApi, type User, type UserRole } from '@/api/sutradhar';

export interface Session {
  user: User | null;
  offline: boolean;
}

export interface DemoAccount {
  username: string;
  password: string;
  role: UserRole;
  label: string;
  blurb: string;
}

const SESSION_KEY = 'sutradhar.session';
const DEMO_PASSWORD = import.meta.env.VITE_DEMO_PASSWORD || 'Sutradhar@123';

export const DEMO_ACCOUNTS: DemoAccount[] = [
  {
    username: 'demo_authority',
    password: DEMO_PASSWORD,
    role: 'CITY_AUTHORITY',
    label: 'City Authority',
    blurb: 'Commissioner’s office — runs scenarios and signs off response plans',
  },
  {
    username: 'demo_analyst',
    password: DEMO_PASSWORD,
    role: 'ANALYST',
    label: 'Climate Analyst',
    blurb: 'Builds scenarios, inspects cascades and allocates resources',
  },
  {
    username: 'demo_viewer',
    password: DEMO_PASSWORD,
    role: 'VIEWER',
    label: 'Viewer',
    blurb: 'Read-only monitoring of the digital twin and reports',
  },
  {
    username: 'demo_admin',
    password: DEMO_PASSWORD,
    role: 'ADMIN',
    label: 'Administrator',
    blurb: 'Manages accounts, roles and reference data',
  },
];

const ROLE_LABEL: Record<UserRole, string> = {
  ADMIN: 'Administrator',
  CITY_AUTHORITY: 'City Authority',
  ANALYST: 'Climate Analyst',
  VIEWER: 'Viewer',
};

export function roleLabel(role?: UserRole | null): string {
  return role ? ROLE_LABEL[role] : 'Guest';
}

export function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Session;
    if (parsed?.offline) return { user: null, offline: true };
    return parsed?.user ? parsed : null;
  } catch {
    return null;
  }
}

function persist(session: Session): void {
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export async function signIn(username: string, password: string): Promise<Session> {
  const response = await sutradharApi.login(username.trim(), password);
  const user = response.user ?? (await sutradharApi.profile()).user;
  const session: Session = { user, offline: false };
  persist(session);
  return session;
}

export function startOfflineSession(): Session {
  sutradharApi.logout();
  const session: Session = { user: null, offline: true };
  persist(session);
  return session;
}

export function endSession(): void {
  sutradharApi.logout();
  localStorage.removeItem(SESSION_KEY);
}

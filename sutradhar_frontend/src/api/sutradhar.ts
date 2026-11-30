/**
 * Typed client for the SUTRADHAR AI Django backend (/api/v1).
 * Auth tokens are kept in localStorage; the client transparently refreshes
 * an expired access token once before surfacing an error.
 */

const env = import.meta.env as Record<string, string | undefined>;

export const API_BASE_URL = env.VITE_API_BASE_URL || '/api/v1';

const ACCESS_KEY = 'sutradhar.access';
const REFRESH_KEY = 'sutradhar.refresh';

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: unknown;
}

export class SutradharApiError extends Error {
  code: string;
  status: number;
  details?: unknown;

  constructor(status: number, payload: ApiErrorDetail | undefined, fallback: string) {
    super(payload?.message || fallback);
    this.name = 'SutradharApiError';
    this.status = status;
    this.code = payload?.code || 'request_failed';
    this.details = payload?.details;
  }
}

export const tokenStore = {
  get access() {
    return localStorage.getItem(ACCESS_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  set(access: string, refresh?: string) {
    localStorage.setItem(ACCESS_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  auth?: boolean;
  retry?: boolean;
}

async function parseBody(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return {};
  try {
    return JSON.parse(text);
  } catch {
    return { raw: text };
  }
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, auth = true, retry = true } = options;
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth && tokenStore.access) headers.Authorization = `Bearer ${tokenStore.access}`;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (response.status === 401 && retry && tokenStore.refresh) {
    try {
      await refreshAccessToken();
      return request<T>(path, { ...options, retry: false });
    } catch {
      tokenStore.clear();
    }
  }

  const data = await parseBody(response);

  if (!response.ok) {
    const envelope = data as { error?: ApiErrorDetail };
    throw new SutradharApiError(response.status, envelope.error, response.statusText);
  }

  return data as T;
}

async function refreshAccessToken(): Promise<void> {
  const refresh = tokenStore.refresh;
  if (!refresh) throw new Error('No refresh token available.');
  const response = await fetch(`${API_BASE_URL}/auth/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  });
  const data = (await parseBody(response)) as { access?: string };
  if (!response.ok || !data.access) throw new Error('Unable to refresh session.');
  tokenStore.set(data.access);
}

// ---------------------------------------------------------------------------
// Payload types
// ---------------------------------------------------------------------------
export type UserRole = 'ADMIN' | 'CITY_AUTHORITY' | 'ANALYST' | 'VIEWER';

export interface User {
  id: number;
  username: string;
  email: string;
  role: UserRole;
  created_at: string;
  is_staff: boolean;
}

export interface AuthResponse {
  success?: boolean;
  message?: string;
  user: User;
  tokens?: { access: string; refresh: string };
  access?: string;
  refresh?: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface City {
  id: number;
  name: string;
  state: string;
  country: string;
  latitude: number;
  longitude: number;
  population: number;
  description: string;
  is_synthetic: boolean;
  wards_count: number;
  wards?: Ward[];
}

export interface GeoPolygon {
  type: 'Polygon';
  coordinates: number[][][];
}

export interface Ward {
  id: number;
  city_id: number;
  name: string;
  ward_code: string;
  zone_name: string;
  zone_code: string;
  population: number;
  latitude: number;
  longitude: number;
  boundary: GeoPolygon | Record<string, never>;
  heat_island: number;
  vulnerability_score: number;
  population_density: number;
  elderly_population_percentage: number;
  outdoor_worker_percentage: number;
  cooling_access_percentage: number;
  is_synthetic: boolean;
}

export type InfrastructureType =
  | 'POWER_SUBSTATION'
  | 'WATER_PUMP'
  | 'HOSPITAL'
  | 'COOLING_CENTRE';

export interface Infrastructure {
  id: number;
  city_id: number;
  ward_id: number;
  ward_code: string;
  ward_name: string;
  name: string;
  infrastructure_type: InfrastructureType;
  latitude: number;
  longitude: number;
  capacity: number;
  current_status: 'OPERATIONAL' | 'DEGRADED' | 'OFFLINE';
  criticality_score: number;
  backup_capacity: number;
  metadata: Record<string, unknown>;
  is_synthetic: boolean;
}

export interface Dependency {
  id: number;
  source_id: number;
  source_name: string;
  target_id: number;
  target_name: string;
  dependency_type: string;
  dependency_strength: number;
  impact_multiplier: number;
  description: string;
}

export interface DependencyGraph {
  directed: boolean;
  nodes: Array<{
    id: number;
    name: string;
    infrastructure_type: InfrastructureType;
    ward_id: number;
    ward_code: string;
    criticality_score: number;
    current_status: string;
    simulated_status?: string;
    disruption_score?: number;
    latitude: number;
    longitude: number;
  }>;
  edges: Array<{
    id?: number;
    source: number;
    target: number;
    dependency_type: string;
    dependency_strength: number;
    impact_multiplier: number;
    description: string;
  }>;
}

export interface Scenario {
  id: number;
  city_id: number;
  city_name: string;
  created_by_username: string | null;
  name: string;
  temperature: number;
  duration_days: number;
  heat_severity: 'NORMAL' | 'MODERATE' | 'HIGH' | 'EXTREME';
  power_disruption_percentage: number;
  water_reduction_percentage: number;
  hospital_capacity_reduction_percentage: number;
  scenario_configuration: Record<string, unknown>;
  created_at: string;
}

export interface CreateScenarioInput {
  city_id: number;
  name: string;
  temperature: number;
  duration_days: number;
  heat_severity: Scenario['heat_severity'];
  power_disruption_percentage?: number;
  water_reduction_percentage?: number;
  hospital_capacity_reduction_percentage?: number;
  scenario_configuration?: Record<string, unknown>;
}

export interface WardImpact {
  ward_id: number;
  ward_code: string;
  ward_name: string;
  population: number;
  vulnerability_score: number;
  heat_stress: number;
  electricity_disruption: number;
  water_disruption: number;
  healthcare_pressure: number;
  impact_score: number;
  risk_classification: 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
  exposed_population: number;
  vulnerable_population_exposed: number;
  primary_drivers: string[];
  interventions_applied: Array<{ ward_id: number; type: string; quantity: number }>;
}

export interface SimulationResultPayload {
  overall_severity: number;
  risk_classification: string;
  heat_stress: number;
  sector_impacts: { heat: number; electricity: number; water: number; healthcare: number };
  service_availability: Record<string, number>;
  sector_details: Record<string, unknown>;
  population_exposure: number;
  vulnerable_population_exposure: number;
  ward_impacts: WardImpact[];
  impact_summary: {
    overall_crisis_severity: number;
    risk_classification: string;
    affected_infrastructure_count: number;
    high_risk_wards_count: number;
    critical_wards_count: number;
    population_exposure: number;
    high_risk_wards: Array<Record<string, unknown>>;
    critical_infrastructure: Array<Record<string, unknown>>;
    ward_risk_distribution: Record<string, number>;
    [key: string]: unknown;
  };
  affected_infrastructure: Array<Record<string, unknown>>;
  infrastructure_status_changes: Array<Record<string, unknown>>;
  cascading_pathways: Array<{
    path: Array<{ id: number; name: string; infrastructure_type: string }>;
    source: number;
    target: number;
    pathway_score: number;
    coupling: number;
    description: string;
  }>;
  dependency_graph: DependencyGraph;
  propagation: Record<string, unknown>;
  interventions_applied: Array<{ ward_id: number; intervention_type: string; quantity: number }>;
  assumptions: string[];
  synthetic_data: boolean;
  generated_at: string;
  [key: string]: unknown;
}

export interface RunSimulationResponse {
  success: boolean;
  scenario_id: number;
  simulation_status: 'COMPLETED' | 'FAILED';
  result_id: number;
  overall_severity: number;
  heat_stress: number;
  risk_classification: string;
  sector_impacts: SimulationResultPayload['sector_impacts'];
  service_availability: Record<string, number>;
  high_risk_wards: Array<Record<string, unknown>>;
  affected_infrastructure: Array<Record<string, unknown>>;
  population_exposure: number;
  vulnerable_population_exposure: number;
  cascading_pathways: SimulationResultPayload['cascading_pathways'];
  assumptions: string[];
  interventions_applied: SimulationResultPayload['interventions_applied'];
  synthetic_data: boolean;
}

export interface SimulationResultsResponse {
  success: boolean;
  scenario_id: number;
  result_id: number;
  simulation_status: string;
  created_at: string;
  overall_severity: number;
  sector_impacts: SimulationResultPayload['sector_impacts'];
  population_exposure: number;
  assumptions: string[];
  results: SimulationResultPayload;
}

export interface AIResponsePayload {
  executive_summary: string;
  critical_findings: string[];
  cascading_impacts: string[];
  recommendations: Array<string | Record<string, unknown>>;
  priority_wards: Array<string | Record<string, unknown>>;
  resource_tradeoffs: string[];
  assumptions: string[];
  uncertainties: string[];
}

export interface AIResponseEnvelope {
  success: boolean;
  scenario_id: number;
  report_id?: number;
  source: 'GEMINI' | 'FALLBACK';
  model?: string;
  fallback_used?: boolean;
  ai_response: AIResponsePayload;
}

export interface Intervention {
  id: number;
  scenario_id: number;
  ward_id: number;
  ward_code: string;
  ward_name: string;
  intervention_type: 'WATER_TANKER' | 'BACKUP_GENERATOR' | 'COOLING_CENTRE_SLOTS';
  resource_quantity: number;
  priority: 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
  recommendation: string;
  expected_modelled_impact_reduction: number;
  created_at: string;
}

export interface OptimiseResponse {
  success: boolean;
  scenario_id: number;
  message: string;
  method?: string;
  allocations?: Array<Record<string, unknown>>;
  interventions: Intervention[];
  inventory_before: Record<string, number>;
  inventory_after: Record<string, number>;
  allocated_totals: Record<string, number>;
  note: string;
}

export interface Comparison {
  baseline_scenario_id: number;
  intervention_scenario_id: number;
  baseline_severity: number;
  intervention_severity: number;
  modelled_impact_reduction_points: number;
  modelled_impact_reduction_percentage: number;
  sector_comparison: Record<
    string,
    { baseline: number; intervention: number; absolute_change: number; relative_reduction_percentage: number }
  >;
  ward_comparison: Array<Record<string, unknown>>;
  resource_utilisation: Record<string, Record<string, unknown>>;
  critical_infrastructure: Record<string, unknown>;
  population_exposure: {
    baseline: number;
    intervention: number;
    absolute_change: number;
    change_percentage: number;
    relative_reduction_percentage: number;
  };
  label: string;
}

export interface ComparisonResponse {
  success: boolean;
  comparison: Comparison;
}

// ---------------------------------------------------------------------------
// Client
// ---------------------------------------------------------------------------
export const sutradharApi = {
  // Auth
  async login(username: string, password: string): Promise<AuthResponse> {
    const data = await request<AuthResponse>('/auth/login/', {
      method: 'POST',
      body: { username, password },
      auth: false,
    });
    tokenStore.set(data.access!, data.refresh);
    return data;
  },

  async register(input: {
    username: string;
    password: string;
    email?: string;
    role?: Exclude<UserRole, 'ADMIN'>;
  }): Promise<AuthResponse> {
    const data = await request<AuthResponse>('/auth/register/', {
      method: 'POST',
      body: input,
      auth: false,
    });
    if (data.tokens) tokenStore.set(data.tokens.access, data.tokens.refresh);
    return data;
  },

  logout(): void {
    tokenStore.clear();
  },

  profile(): Promise<{ success: boolean; user: User }> {
    return request('/auth/profile/');
  },

  // Cities and assets
  health(): Promise<{ success: boolean; status: string }> {
    return request('/health/', { auth: false });
  },

  listCities(): Promise<Paginated<City>> {
    return request('/cities/');
  },

  getCity(cityId: number): Promise<City> {
    return request(`/cities/${cityId}/`);
  },

  getWards(cityId: number): Promise<{ success: boolean; city: City; wards: Ward[] }> {
    return request(`/cities/${cityId}/wards/`);
  },

  getCityInfrastructure(cityId: number, type?: InfrastructureType) {
    const query = type ? `?type=${type}` : '';
    return request<{ success: boolean; count: number; infrastructure: Infrastructure[] }>(
      `/cities/${cityId}/infrastructure/${query}`,
    );
  },

  getDependencies(cityId: number) {
    return request<{ success: boolean; count: number; dependencies: Dependency[] }>(
      `/cities/${cityId}/dependencies/`,
    );
  },

  getDependencyGraph(cityId: number) {
    return request<{ success: boolean; graph: DependencyGraph }>(
      `/cities/${cityId}/dependency-graph/`,
    );
  },

  getResources(cityId: number): Promise<unknown> {
    return request(`/cities/${cityId}/resources/`);
  },

  getWeather(cityId: number): Promise<unknown> {
    return request(`/cities/${cityId}/weather/`);
  },

  listInfrastructure(): Promise<unknown> {
    return request('/infrastructure/');
  },

  getInfrastructureTypes(): Promise<unknown> {
    return request('/infrastructure/types/');
  },

  // Scenarios
  createScenario(input: CreateScenarioInput): Promise<{
    success: boolean;
    scenario_id: number;
    message: string;
    scenario: Scenario;
  }> {
    return request('/scenarios/', { method: 'POST', body: input });
  },

  listScenarios(): Promise<{ success: boolean; count: number; scenarios: Scenario[] }> {
    return request('/scenarios/');
  },

  getScenario(scenarioId: number): Promise<{
    success: boolean;
    scenario: Scenario;
    latest_result: {
      id: number;
      simulation_status: string;
      overall_severity: number;
      created_at: string;
      [key: string]: unknown;
    } | null;
  }> {
    return request(`/scenarios/${scenarioId}/`);
  },

  deleteScenario(scenarioId: number): Promise<void> {
    return request(`/scenarios/${scenarioId}/`, { method: 'DELETE' });
  },

  // Simulation and analysis
  runSimulation(scenarioId: number): Promise<RunSimulationResponse> {
    return request(`/scenarios/${scenarioId}/run/`, { method: 'POST' });
  },

  getResults(scenarioId: number): Promise<SimulationResultsResponse> {
    return request(`/scenarios/${scenarioId}/results/`);
  },

  getImpactAnalysis(scenarioId: number): Promise<unknown> {
    return request(`/scenarios/${scenarioId}/impact-analysis/`);
  },

  getWardImpacts(scenarioId: number): Promise<{ success: boolean; ward_impacts: WardImpact[] }> {
    return request(`/scenarios/${scenarioId}/ward-impacts/`);
  },

  getCascadingPathways(scenarioId: number): Promise<unknown> {
    return request(`/scenarios/${scenarioId}/cascading-pathways/`);
  },

  // AI response
  generateAIResponse(scenarioId: number): Promise<AIResponseEnvelope> {
    return request(`/scenarios/${scenarioId}/generate-response/`, { method: 'POST' });
  },

  getAIResponse(scenarioId: number): Promise<AIResponseEnvelope> {
    return request(`/scenarios/${scenarioId}/ai-response/`);
  },

  // Resource optimisation
  optimiseResources(scenarioId: number): Promise<OptimiseResponse> {
    return request(`/scenarios/${scenarioId}/optimise-resources/`, { method: 'POST' });
  },

  getInterventions(scenarioId: number): Promise<{
    success: boolean;
    count: number;
    interventions: Intervention[];
  }> {
    return request(`/scenarios/${scenarioId}/interventions/`);
  },

  // Comparison
  compareScenarios(baselineScenarioId: number, interventionScenarioId: number): Promise<ComparisonResponse> {
    return request('/scenarios/compare/', {
      method: 'POST',
      body: {
        baseline_scenario_id: baselineScenarioId,
        intervention_scenario_id: interventionScenarioId,
      },
    });
  },
};

export default sutradharApi;
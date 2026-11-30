// Illustrative sample data for SUTRADHAR AI.
// All figures are simulated for demonstration purposes.

export interface Ward {
  id: string;
  name: string;
  zone?: string;
  population: number;
  vulnerability: number; // 0-100 composite social vulnerability
  heatIsland: number; // deg C above city mean
  x: number; // map coords 0-100
  y: number;
  polygon: [number, number][]; // simplified ward boundary
}

export interface Facility {
  id: string;
  name: string;
  type: 'hospital' | 'substation' | 'water' | 'cooling';
  ward: string;
  wardName?: string;
  x: number;
  y: number;
  capacity: number;
  criticality: number; // 0-100
}

export const WARDS: Ward[] = [
  {
    id: 'W-01', name: 'Harbour East', population: 182000, vulnerability: 78, heatIsland: 3.4, x: 78, y: 30,
    polygon: [[70, 8], [96, 10], [98, 38], [88, 46], [72, 44], [64, 34], [72, 26]],
  },
  {
    id: 'W-02', name: 'Old Market', population: 264000, vulnerability: 88, heatIsland: 4.1, x: 58, y: 56,
    polygon: [[40, 42], [48, 26], [64, 34], [72, 44], [68, 62], [56, 82], [40, 74], [34, 58]],
  },
  {
    id: 'W-03', name: 'Riverside North', population: 141000, vulnerability: 52, heatIsland: 2.2, x: 32, y: 22,
    polygon: [[6, 10], [44, 6], [48, 26], [40, 42], [4, 44], [2, 24]],
  },
  {
    id: 'W-04', name: 'Industrial Belt', population: 96000, vulnerability: 64, heatIsland: 3.8, x: 24, y: 68,
    polygon: [[4, 44], [40, 42], [34, 58], [40, 74], [28, 86], [10, 82], [2, 64]],
  },
  {
    id: 'W-05', name: 'Green Heights', population: 118000, vulnerability: 31, heatIsland: 1.1, x: 62, y: 14,
    polygon: [[44, 6], [70, 8], [72, 26], [64, 34], [48, 26]],
  },
  {
    id: 'W-06', name: 'Transit Hub', population: 205000, vulnerability: 58, heatIsland: 2.9, x: 46, y: 88,
    polygon: [[28, 86], [40, 74], [56, 82], [52, 96], [30, 100], [16, 94]],
  },
  {
    id: 'W-07', name: 'Lakeview', population: 87000, vulnerability: 24, heatIsland: 0.9, x: 86, y: 62,
    polygon: [[72, 44], [88, 46], [98, 38], [96, 60], [94, 76], [80, 68], [68, 62]],
  },
  {
    id: 'W-08', name: 'Nandanam', population: 158000, vulnerability: 71, heatIsland: 3.1, x: 86, y: 88,
    polygon: [[68, 62], [80, 68], [94, 76], [92, 92], [74, 98], [56, 82]],
  },
];

export const FACILITIES: Facility[] = [
  { id: 'H1', name: 'City General Hospital', type: 'hospital', ward: 'W-02', x: 55, y: 50, capacity: 1200, criticality: 92 },
  { id: 'H2', name: 'St. Mary Medical', type: 'hospital', ward: 'W-03', x: 30, y: 20, capacity: 640, criticality: 74 },
  { id: 'H3', name: 'Harbour Trauma Centre', type: 'hospital', ward: 'W-01', x: 80, y: 28, capacity: 460, criticality: 81 },
  { id: 'H4', name: 'Southpoint Clinic', type: 'hospital', ward: 'W-06', x: 44, y: 86, capacity: 220, criticality: 55 },
  { id: 'S1', name: 'Grid Substation Alpha', type: 'substation', ward: 'W-04', x: 20, y: 62, capacity: 400, criticality: 96 },
  { id: 'S2', name: 'Grid Substation Beta', type: 'substation', ward: 'W-07', x: 88, y: 60, capacity: 350, criticality: 88 },
  { id: 'S3', name: 'Riverside Substation', type: 'substation', ward: 'W-03', x: 36, y: 16, capacity: 280, criticality: 79 },
  { id: 'W1', name: 'Central Water Works', type: 'water', ward: 'W-05', x: 64, y: 10, capacity: 500, criticality: 94 },
  { id: 'W2', name: 'East Pumping Station', type: 'water', ward: 'W-08', x: 90, y: 92, capacity: 210, criticality: 68 },
  { id: 'C1', name: 'Cooling Centre — Civic Hall', type: 'cooling', ward: 'W-02', x: 60, y: 60, capacity: 800, criticality: 40 },
  { id: 'C2', name: 'Cooling Centre — North Library', type: 'cooling', ward: 'W-03', x: 26, y: 28, capacity: 350, criticality: 35 },
  { id: 'C3', name: 'Cooling Centre — Lake Pavilion', type: 'cooling', ward: 'W-07', x: 82, y: 70, capacity: 280, criticality: 30 },
];

export const FACILITY_META: Record<Facility['type'], { label: string; color: string; ring: string }> = {
  hospital: { label: 'Hospital', color: '#e11d48', ring: 'rgba(225,29,72,0.35)' },
  substation: { label: 'Power Substation', color: '#fb5e0e', ring: 'rgba(251,94,14,0.35)' },
  water: { label: 'Water Facility', color: '#2794a6', ring: 'rgba(39,148,166,0.35)' },
  cooling: { label: 'Cooling Centre', color: '#19ae70', ring: 'rgba(25,174,112,0.35)' },
};

export interface ScenarioParams {
  temperature: number; // peak deg C
  duration: number; // days
  gridDisruption: number; // 0-100
  waterDisruption: number; // 0-100
  transitDisruption: number; // 0-100
}

export const DEFAULT_SCENARIO: ScenarioParams = {
  temperature: 41,
  duration: 4,
  gridDisruption: 25,
  waterDisruption: 15,
  transitDisruption: 20,
};

export interface NodeStress {
  id: string;
  label: string;
  domain: 'heat' | 'power' | 'water' | 'transit' | 'health';
  stress: number; // 0-100
}

export interface EdgeFlow {
  from: string;
  to: string;
  weight: number; // 0-1 coupling strength
}

export const DOMAINS: Record<NodeStress['domain'], { label: string; color: string; desc: string }> = {
  heat: { label: 'Heat', color: '#f97f36', desc: 'Thermal load on population & assets' },
  power: { label: 'Electricity', color: '#fb5e0e', desc: 'Generation, grid & substations' },
  water: { label: 'Water Supply', color: '#2794a6', desc: 'Treatment, pumping & distribution' },
  transit: { label: 'Transportation', color: '#8492ab', desc: 'Roads, rail & emergency mobility' },
  health: { label: 'Healthcare', color: '#e11d48', desc: 'Hospitals, EMS & clinical surge' },
};

// Node positions on a 100x60 canvas for the cascade graph
export const CASCADE_NODES: { id: NodeStress['domain']; x: number; y: number }[] = [
  { id: 'heat', x: 50, y: 8 },
  { id: 'power', x: 22, y: 32 },
  { id: 'water', x: 78, y: 32 },
  { id: 'transit', x: 30, y: 62 },
  { id: 'health', x: 62, y: 66 },
];

export const CASCADE_EDGES: EdgeFlow[] = [
  { from: 'heat', to: 'power', weight: 0.9 },
  { from: 'heat', to: 'water', weight: 0.7 },
  { from: 'heat', to: 'transit', weight: 0.45 },
  { from: 'heat', to: 'health', weight: 0.6 },
  { from: 'power', to: 'water', weight: 0.85 },
  { from: 'power', to: 'transit', weight: 0.75 },
  { from: 'power', to: 'health', weight: 0.95 },
  { from: 'water', to: 'health', weight: 0.7 },
  { from: 'transit', to: 'health', weight: 0.55 },
];

export function nodeLabel(d: NodeStress['domain']): string {
  return DOMAINS[d].label;
}

// Deterministic pseudo-random from string seed for stable "simulation" values
function seeded(seed: string): () => number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return () => {
    h = Math.imul(h ^ (h >>> 15), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    return ((h ^= h >>> 16) >>> 0) / 4294967296;
  };
}

export interface WardImpact {
  ward: Ward;
  heatStress: number;
  outageRisk: number;
  waterRisk: number;
  accessRisk: number;
  overall: number;
  affectedVulnerable: number;
}

export interface SimulationResult {
  params: ScenarioParams;
  wards: WardImpact[];
  nodeStress: Record<NodeStress['domain'], number>;
  affectedPopulation: number;
  vulnerableAffected: number;
  hospitalSurge: number; // % over baseline capacity
  powerOutageHours: number;
  waterInterruption: number; // % households
  transitReliability: number; // %
  riskIndex: number; // 0-100 composite
  economicLoss: number; // crores
}

export function runSimulation(params: ScenarioParams): SimulationResult {
  const tExcess = Math.max(0, params.temperature - 36); // heat above comfort threshold
  const dur = params.duration;

  const heatLoad = Math.min(100, (tExcess / 14) * 70 + (dur / 10) * 30);
  const power = Math.min(100, params.gridDisruption * 0.75 + heatLoad * 0.35);
  const water = Math.min(100, params.waterDisruption * 0.7 + power * 0.3 + heatLoad * 0.2);
  const transit = Math.min(100, params.transitDisruption * 0.75 + power * 0.2 + heatLoad * 0.15);
  const health = Math.min(100, heatLoad * 0.45 + power * 0.3 + water * 0.2 + transit * 0.2);

  const nodeStress: Record<NodeStress['domain'], number> = {
    heat: heatLoad,
    power,
    water,
    transit,
    health,
  };

  const wards: WardImpact[] = WARDS.map((w) => {
    const rnd = seeded(w.id + params.temperature + params.duration);
    const heatStress = Math.min(100, heatLoad + w.heatIsland * 4 + w.vulnerability * 0.15 + rnd() * 6);
    const outageRisk = Math.min(100, power * 0.9 + w.vulnerability * 0.1 + rnd() * 8);
    const waterRisk = Math.min(100, water * 0.9 + w.vulnerability * 0.08 + rnd() * 8);
    const accessRisk = Math.min(100, transit * 0.85 + w.vulnerability * 0.12 + rnd() * 8);
    const overall = heatStress * 0.3 + outageRisk * 0.25 + waterRisk * 0.2 + accessRisk * 0.25;
    const vulnerableRate = 0.22 + (w.vulnerability / 100) * 0.14; // share of population
    return {
      ward: w,
      heatStress,
      outageRisk,
      waterRisk,
      accessRisk,
      overall,
      affectedVulnerable: Math.round(w.population * vulnerableRate * (overall / 100)),
    };
  });

  const affectedPopulation = Math.round(
    WARDS.reduce((acc, w) => acc + w.population * (wards.find((x) => x.ward === w)!.overall / 100), 0),
  );
  const vulnerableAffected = wards.reduce((acc, x) => acc + x.affectedVulnerable, 0);

  const riskIndex = wards.reduce((acc, x) => acc + x.overall, 0) / wards.length;

  return {
    params,
    wards,
    nodeStress,
    affectedPopulation,
    vulnerableAffected,
    hospitalSurge: health * 0.9,
    powerOutageHours: power * dur * 0.09,
    waterInterruption: water * 0.82,
    transitReliability: 100 - transit * 0.88,
    riskIndex,
    economicLoss: (riskIndex * riskIndex) / 240 + dur * 1.4 + params.gridDisruption * 0.05,
  };
}

export interface Intervention {
  id: string;
  title: string;
  domain: NodeStress['domain'];
  description: string;
  costCr: number; // INR crores
  riskReduction: number; // 0-15 pts off risk index
  leadTime: number; // hours to activate
  priorityAreas: string[]; // ward ids
  confidence: number; // 0-100 AI confidence
  rationale: string;
}

export const INTERVENTIONS: Intervention[] = [
  {
    id: 'AI-01',
    title: 'Pre-cool grid & dispatch mobile substations',
    domain: 'power',
    description:
      'Pre-cool critical feeders during off-peak hours and stage two mobile substations at Grid Substation Alpha to absorb transformer thermal load.',
    costCr: 4.2,
    riskReduction: 6.5,
    leadTime: 12,
    priorityAreas: ['W-04', 'W-02', 'W-01'],
    confidence: 91,
    rationale:
      'Substation Alpha carries 96 criticality with transformer headroom already reduced at 41°C. Pre-cooling shifts ~18% of peak load away from the stress window, modelling shows a 31% drop in outage probability for dependent hospitals.',
  },
  {
    id: 'AI-02',
    title: 'Activate 12 additional cooling centres',
    domain: 'heat',
    description:
      'Convert community halls, schools and metro waiting areas into cooling centres across high-vulnerability wards with shuttle access.',
    costCr: 1.8,
    riskReduction: 4.5,
    leadTime: 6,
    priorityAreas: ['W-02', 'W-08', 'W-06'],
    confidence: 95,
    rationale:
      'Old Market and Nandanam combine heat-island deltas above 3°C with vulnerability indices above 70. Historical analogues show cooling access reduces heat-related EMS calls by 24-38% during day 2-4 of a heatwave.',
  },
  {
    id: 'AI-03',
    title: 'Water tanker priority corridors',
    domain: 'water',
    description:
      'Reroute 40 tankers along pre-planned corridors serving wards where pumping stations risk pressure loss below statutory minimums.',
    costCr: 2.4,
    riskReduction: 3.8,
    leadTime: 8,
    priorityAreas: ['W-08', 'W-04', 'W-06'],
    confidence: 88,
    rationale:
      'East Pumping Station depends on two feeders from Substation Beta. Simulated outage hours above 6 push pressure below minimum for ~52,000 residents; corridor routing keeps critical hydrants and dialysis supply within 20 minutes.',
  },
  {
    id: 'AI-04',
    title: 'Hospital UPS & black-start audit',
    domain: 'health',
    description:
      'Verify UPS autonomy at City General and Harbour Trauma; pre-position generators for the ICU and cold-chain pharmacy.',
    costCr: 3.1,
    riskReduction: 5.2,
    leadTime: 18,
    priorityAreas: ['W-02', 'W-01'],
    confidence: 93,
    rationale:
      'Healthcare stress compounds quadratically once grid stress passes 60: every +10 grid points adds ~7 surge points as referrals block. Guaranteeing 8h autonomy decouples the steepest cascade edge.',
  },
  {
    id: 'AI-05',
    title: 'Signal-free EMS & transit relief lanes',
    domain: 'transit',
    description:
      'Corridor-based green waves for ambulances plus shuttle links from cooling centres to high-density blocks.',
    costCr: 1.2,
    riskReduction: 2.9,
    leadTime: 4,
    priorityAreas: ['W-06', 'W-02'],
    confidence: 84,
    rationale:
      'Transit Hub sits on the ambulance path between three hospitals. A 12% response-time saving during peak heat is worth an estimated 3-5 avoided critical outcomes per heatwave day in this district.',
  },
  {
    id: 'AI-06',
    title: 'Vulnerable-household outreach sweeps',
    domain: 'heat',
    description:
      'Ward-level volunteers run door-knock and robocall sweeps for elderly, dialysis patients and infants in top-decile vulnerability blocks.',
    costCr: 0.6,
    riskReduction: 2.2,
    leadTime: 3,
    priorityAreas: ['W-02', 'W-01', 'W-08'],
    confidence: 90,
    rationale:
      'Registry cross-match identifies ~38,400 residents needing direct contact. Early-warning contact reduces discovery delay by a median 5.5 hours — the strongest single predictor of heat-stroke survival.',
  },
];

export interface ScenarioOption {
  id: string;
  name: string;
  description: string;
  params: ScenarioParams;
  withInterventions: boolean;
}

export const BASELINE_SIM: SimulationResult = runSimulation(DEFAULT_SCENARIO);

export function withInterventions(res: SimulationResult, applied: Intervention[]): SimulationResult {
  if (applied.length === 0) return res;
  const totalCut = applied.reduce((acc, i) => acc + i.riskReduction, 0);
  const cut = Math.min(res.riskIndex * 0.75, totalCut);
  const scale = (res.riskIndex - cut) / res.riskIndex;
  return {
    ...res,
    wards: res.wards.map((w) => ({
      ...w,
      heatStress: Math.max(0, w.heatStress * (0.65 + 0.35 * scale)),
      outageRisk: Math.max(0, w.outageRisk * (0.6 + 0.4 * scale)),
      waterRisk: Math.max(0, w.waterRisk * (0.65 + 0.35 * scale)),
      accessRisk: Math.max(0, w.accessRisk * (0.7 + 0.3 * scale)),
      overall: Math.max(0, w.overall * (0.62 + 0.38 * scale)),
      affectedVulnerable: Math.round(w.affectedVulnerable * (0.58 + 0.42 * scale)),
    })),
    nodeStress: {
      heat: Math.max(0, res.nodeStress.heat * (0.72 + 0.28 * scale)),
      power: Math.max(0, res.nodeStress.power * (0.6 + 0.4 * scale)),
      water: Math.max(0, res.nodeStress.water * (0.65 + 0.35 * scale)),
      transit: Math.max(0, res.nodeStress.transit * (0.68 + 0.32 * scale)),
      health: Math.max(0, res.nodeStress.health * (0.6 + 0.4 * scale)),
    },
    affectedPopulation: Math.round(res.affectedPopulation * (0.6 + 0.4 * scale)),
    vulnerableAffected: Math.round(res.vulnerableAffected * (0.58 + 0.42 * scale)),
    hospitalSurge: Math.max(0, res.hospitalSurge * (0.6 + 0.4 * scale)),
    powerOutageHours: Math.max(0, res.powerOutageHours * (0.55 + 0.45 * scale)),
    waterInterruption: Math.max(0, res.waterInterruption * (0.65 + 0.35 * scale)),
    transitReliability: Math.min(100, res.transitReliability + (100 - res.transitReliability) * 0.45),
    riskIndex: res.riskIndex * (0.62 + 0.38 * scale),
    economicLoss: res.economicLoss * (0.6 + 0.4 * scale),
  };
}

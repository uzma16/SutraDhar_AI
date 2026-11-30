/**
 * Bridges the Django API into the dashboard.
 * The local model is used for instant feedback and as an offline fallback;
 * whenever the backend is reachable, ward impacts and severity come from the
 * real simulation engine.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  sutradharApi,
  SutradharApiError,
  type City,
  type GeoPolygon,
  type Infrastructure as ApiInfrastructure,
  type Scenario,
  type SimulationResultsResponse,
  type Ward as ApiWard,
} from '@/api/sutradhar';
import {
  runSimulation,
  type Facility,
  type ScenarioParams,
  type SimulationResult,
  type Ward as MapWard,
  type WardImpact,
} from '@/data/model';

export type DataMode = 'connecting' | 'live' | 'local';

export interface WeatherSnapshot {
  available: boolean;
  temperature?: number;
  humidity?: number;
  apparent?: number;
  observedAt?: string;
}

export interface AiBrief {
  source: 'GEMINI' | 'FALLBACK';
  model?: string;
  summary: string;
  findings: string[];
  updatedAt: string;
}

const MAPTILER_KEY = (import.meta.env.VITE_MAPTILER_KEY as string | undefined)?.trim();
const MAPTILER_STYLE = import.meta.env.VITE_MAPTILER_STYLE || 'streets-v4';

let cityIdCache: number | null = null;

const TRANSIENT_SCENARIO_KEY = 'sutradhar.transient-scenario';

function rememberScenario(id: number): void {
  if (typeof sessionStorage === 'undefined') return;
  const previous = Number(sessionStorage.getItem(TRANSIENT_SCENARIO_KEY));
  sessionStorage.setItem(TRANSIENT_SCENARIO_KEY, String(id));
  if (previous && previous !== id) {
    sutradharApi.deleteScenario(previous).catch(() => {});
  }
}

async function resolveCityId(preferred?: number | null): Promise<number> {
  if (preferred) return preferred;
  if (cityIdCache) return cityIdCache;
  const cities = await sutradharApi.listCities();
  const first = cities.results[0];
  if (!first) throw new Error('The backend has no cities seeded.');
  cityIdCache = first.id;
  return first.id;
}

function heatSeverity(temperature: number): Scenario['heat_severity'] {
  if (temperature >= 45) return 'EXTREME';
  if (temperature >= 41) return 'HIGH';
  if (temperature >= 37) return 'MODERATE';
  return 'NORMAL';
}

async function runScenario(
  params: ScenarioParams,
  preferredCityId?: number | null,
): Promise<{
  scenarioId: number;
  results: SimulationResultsResponse;
}> {
  const cityId = await resolveCityId(preferredCityId);
  const created = await sutradharApi.createScenario({
    city_id: cityId,
    name: `Dashboard run · ${params.temperature}°C · ${params.duration}d`,
    temperature: params.temperature,
    duration_days: params.duration,
    heat_severity: heatSeverity(params.temperature),
    power_disruption_percentage: params.gridDisruption,
    water_reduction_percentage: params.waterDisruption,
    hospital_capacity_reduction_percentage: Math.round(params.transitDisruption * 0.5),
    scenario_configuration: { apply_interventions: false },
  });
  await sutradharApi.runSimulation(created.scenario_id);
  const results = await sutradharApi.getResults(created.scenario_id);
  return { scenarioId: created.scenario_id, results };
}

export interface MapBounds {
  minLon: number;
  maxLon: number;
  minLat: number;
  maxLat: number;
}

/** A rectangle in the map's SVG user-space coordinates. */
export interface MapViewRect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface MapProjection {
  project: (lon: number, lat: number) => [number, number];
  unproject: (x: number, y: number) => [number, number];
  kmPerUnit: number;
  bounds: MapBounds;
}

/** A free-tier XYZ raster tile positioned in the digital-twin SVG coordinate space. */
export interface BasemapTile {
  href: string;
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface BasemapTiles {
  tiles: BasemapTile[];
  extent: { x: number; y: number; width: number; height: number };
  attribution: string;
}

// Mirrors the CityMap SVG viewBox so the basemap fills the panel edge to edge.
const CANVAS = { x: -6, y: -8, width: 112, height: 118 };
const TARGET_RASTER = { width: 848, height: 1264 };
const TILE_ZOOM_MIN = 8;
const TILE_ZOOM_MAX = 15;
const MAX_TILES = 200;

function lonToTileX(lon: number, z: number): number {
  return ((lon + 180) / 360) * 2 ** z;
}

function latToTileY(lat: number, z: number): number {
  const r = (lat * Math.PI) / 180;
  return ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * 2 ** z;
}

function tileLon(x: number, z: number): number {
  return (x / 2 ** z) * 360 - 180;
}

function tileLat(y: number, z: number): number {
  const n = Math.PI - (2 * Math.PI * y) / 2 ** z;
  return (180 / Math.PI) * Math.atan(Math.sinh(n));
}

const MAP_WIDTH = 100;
const MAP_HEIGHT = 110;
const MAP_PAD = 4;
const FALLBACK_BOUNDS = { minLon: 80.1, maxLon: 80.33, minLat: 12.85, maxLat: 13.25 };

function boundaryRing(ward: ApiWard): number[][] {
  const boundary = ward.boundary as GeoPolygon | undefined;
  if (!boundary || !Array.isArray(boundary.coordinates)) return [];
  return boundary.coordinates[0] ?? [];
}

/** Fits the real ward footprint into the map canvas with a true north-up aspect ratio. */
export function buildProjection(wards: ApiWard[]): MapProjection {
  let minLon = Infinity;
  let maxLon = -Infinity;
  let minLat = Infinity;
  let maxLat = -Infinity;
  for (const ward of wards) {
    for (const [lon, lat] of boundaryRing(ward)) {
      if (lon < minLon) minLon = lon;
      if (lon > maxLon) maxLon = lon;
      if (lat < minLat) minLat = lat;
      if (lat > maxLat) maxLat = lat;
    }
  }
  if (!Number.isFinite(minLon)) {
    ({ minLon, maxLon, minLat, maxLat } = FALLBACK_BOUNDS);
  }
  const latMid = (minLat + maxLat) / 2;
  const kmPerDegLat = 110.574;
  const kmPerDegLon = 111.32 * Math.cos((latMid * Math.PI) / 180);
  const spanX = Math.max(0.1, (maxLon - minLon) * kmPerDegLon);
  const spanY = Math.max(0.1, (maxLat - minLat) * kmPerDegLat);
  const scale = Math.min((MAP_WIDTH - 2 * MAP_PAD) / spanX, (MAP_HEIGHT - 2 * MAP_PAD) / spanY);
  const offsetX = (MAP_WIDTH - spanX * scale) / 2;
  const offsetY = (MAP_HEIGHT - spanY * scale) / 2;
  return {
    kmPerUnit: 1 / scale,
    project: (lon, lat) => [
      offsetX + (lon - minLon) * kmPerDegLon * scale,
      offsetY + (maxLat - lat) * kmPerDegLat * scale,
    ],
    unproject: (x, y) => [
      minLon + (x - offsetX) / (kmPerDegLon * scale),
      maxLat - (y - offsetY) / (kmPerDegLat * scale),
    ],
    bounds: { minLon, maxLon, minLat, maxLat },
  };
}

/**
 * Fetches the free-tier XYZ raster tiles (256px) covering the whole map canvas
 * and maps each tile's geographic corners through the local projection. Static
 * Maps PNGs are paid-tier, so the map is assembled from tiles instead. Zoom is
 * the coarsest level whose mosaic still rasterises to at least 848x1264 px, so
 * the backdrop stays sharp without downloading excess tiles. The equirectangular
 * ward projection and Web Mercator tile footprint agree to sub-pixel across
 * Chennai's ~0.4 deg lat span.
 */
export function buildBasemap(projection: MapProjection): BasemapTiles | null {
  if (!MAPTILER_KEY) return null;

  const [leftLon, topLat] = projection.unproject(CANVAS.x, CANVAS.y);
  const [rightLon, bottomLat] = projection.unproject(CANVAS.x + CANVAS.width, CANVAS.y + CANVAS.height);
  const latMid = (topLat + bottomLat) / 2;
  const spanKmX = (rightLon - leftLon) * 111.32 * Math.cos((latMid * Math.PI) / 180);
  const spanKmY = (topLat - bottomLat) * 110.574;

  let zoom = TILE_ZOOM_MIN;
  for (; zoom < TILE_ZOOM_MAX; zoom++) {
    const mpp = (156543.03392 * Math.cos((latMid * Math.PI) / 180)) / 2 ** zoom;
    if ((spanKmX * 1000) / mpp >= TARGET_RASTER.width && (spanKmY * 1000) / mpp >= TARGET_RASTER.height) break;
  }

  const x0 = Math.floor(lonToTileX(leftLon, zoom));
  const x1 = Math.floor(lonToTileX(rightLon, zoom));
  const y0 = Math.floor(latToTileY(topLat, zoom));
  const y1 = Math.floor(latToTileY(bottomLat, zoom));
  if ((x1 - x0 + 1) * (y1 - y0 + 1) > MAX_TILES) return null;

  const tiles: BasemapTile[] = [];
  for (let tx = x0; tx <= x1; tx++) {
    for (let ty = y0; ty <= y1; ty++) {
      const [left, top] = projection.project(tileLon(tx, zoom), tileLat(ty, zoom));
      const [right, bottom] = projection.project(tileLon(tx + 1, zoom), tileLat(ty + 1, zoom));
      const width = right - left;
      const height = bottom - top;
      if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) continue;
      // Bleed each tile slightly so hairline seams don't show between edges.
      tiles.push({
        href: `https://api.maptiler.com/maps/${MAPTILER_STYLE}/256/${zoom}/${tx}/${ty}.png?key=${encodeURIComponent(MAPTILER_KEY)}`,
        x: left - 0.06,
        y: top - 0.06,
        width: width + 0.12,
        height: height + 0.12,
      });
    }
  }
  if (!tiles.length) return null;

  // Veil covers the same canvas so the whole backdrop is toned uniformly.
  const [ex, ey] = projection.project(leftLon, topLat);
  const [ex2, ey2] = projection.project(rightLon, bottomLat);
  return {
    tiles,
    extent: { x: ex, y: ey, width: ex2 - ex, height: ey2 - ey },
    attribution: '© MapTiler © OpenStreetMap contributors',
  };
}

function toMapWard(meta: ApiWard, projection: MapProjection): MapWard {
  const polygon = boundaryRing(meta).map(([lon, lat]) => projection.project(lon, lat));
  const x = polygon.length ? polygon.reduce((a, p) => a + p[0], 0) / polygon.length : 50;
  const y = polygon.length ? polygon.reduce((a, p) => a + p[1], 0) / polygon.length : 55;
  return {
    id: meta.ward_code,
    name: meta.name,
    zone: meta.zone_name,
    population: meta.population,
    vulnerability: meta.vulnerability_score,
    heatIsland: meta.heat_island,
    x,
    y,
    polygon: polygon as [number, number][],
  };
}

const FACILITY_TYPE: Record<ApiInfrastructure['infrastructure_type'], Facility['type']> = {
  HOSPITAL: 'hospital',
  POWER_SUBSTATION: 'substation',
  WATER_PUMP: 'water',
  COOLING_CENTRE: 'cooling',
};

export function projectFacilities(
  items: ApiInfrastructure[],
  projection: MapProjection,
): Facility[] {
  return items.map((item) => {
    const [x, y] = projection.project(item.longitude, item.latitude);
    return {
      id: `A-${item.id}`,
      name: item.name,
      type: FACILITY_TYPE[item.infrastructure_type],
      ward: item.ward_code,
      wardName: item.ward_name,
      x,
      y,
      capacity: item.capacity,
      criticality: item.criticality_score,
    };
  });
}

export function adaptResult(
  payload: SimulationResultsResponse,
  params: ScenarioParams,
  wardMeta: ApiWard[],
): SimulationResult {
  const res = payload.results;
  const local = runSimulation(params);
  const impactByCode = new Map(res.ward_impacts.map((w) => [w.ward_code, w]));
  const projection = buildProjection(wardMeta);

  const wards: WardImpact[] = wardMeta.map((meta) => {
    const b = impactByCode.get(meta.ward_code);
    return {
      ward: toMapWard(meta, projection),
      heatStress: b?.heat_stress ?? 0,
      outageRisk: b?.electricity_disruption ?? 0,
      waterRisk: b?.water_disruption ?? 0,
      accessRisk: b?.healthcare_pressure ?? 0,
      overall: b?.impact_score ?? 0,
      affectedVulnerable: b?.vulnerable_population_exposed ?? 0,
    };
  });

  const sector = res.sector_impacts;
  const heat = sector.heat ?? local.nodeStress.heat;
  const power = sector.electricity ?? local.nodeStress.power;
  const water = sector.water ?? local.nodeStress.water;
  const health = sector.healthcare ?? local.nodeStress.health;
  const transit = Math.min(100, params.transitDisruption * 0.75 + power * 0.2 + heat * 0.15);

  const riskIndex = res.overall_severity ?? local.riskIndex;
  const waterAvailability = res.service_availability?.water ?? 100 - water;

  return {
    params,
    wards,
    nodeStress: { heat, power, water, transit, health },
    affectedPopulation: res.population_exposure ?? local.affectedPopulation,
    vulnerableAffected: res.vulnerable_population_exposure ?? local.vulnerableAffected,
    hospitalSurge: health,
    powerOutageHours: power * params.duration * 0.09,
    waterInterruption: Math.max(0, 100 - waterAvailability),
    transitReliability: Math.max(0, 100 - transit * 0.88),
    riskIndex,
    economicLoss: (riskIndex * riskIndex) / 240 + params.duration * 1.4 + params.gridDisruption * 0.05,
  };
}

function normaliseWeather(payload: unknown): WeatherSnapshot | null {
  const weather = (payload as { weather?: Record<string, unknown> } | null)?.weather;
  if (!weather) return null;
  const number = (key: string) => {
    const value = weather[key];
    return typeof value === 'number' ? value : undefined;
  };
  return {
    available: weather.available === true,
    temperature: number('observed_temperature_c'),
    humidity: number('relative_humidity_percentage'),
    apparent: number('apparent_temperature_c'),
    observedAt: typeof weather.observed_at === 'string' ? weather.observed_at : undefined,
  };
}

function describeError(error: unknown): string {
  if (error instanceof SutradharApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Unable to reach the backend.';
}

export interface LiveSimulation {
  sim: SimulationResult;
  facilities: Facility[] | null;
  basemap: BasemapTiles | null;
  mode: DataMode;
  pending: boolean;
  city: City | null;
  scenarioId: number | null;
  weather: WeatherSnapshot | null;
  error: string | null;
  lastSync: string | null;
  aiBrief: AiBrief | null;
  aiLoading: boolean;
  retry: () => void;
  generateAIBrief: () => Promise<AiBrief | null>;
} {}

export function useLiveSimulation(params: ScenarioParams, cityId?: number | null): LiveSimulation {
  const localSim = useMemo(() => runSimulation(params), [params]);
  const [city, setCity] = useState<City | null>(null);
  const [wards, setWards] = useState<ApiWard[]>([]);
  const [facilities, setFacilities] = useState<Facility[] | null>(null);
  const [basemap, setBasemap] = useState<BasemapTiles | null>(null);
  const [ready, setReady] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [mode, setMode] = useState<DataMode>('connecting');
  const [pending, setPending] = useState(false);
  const [live, setLive] = useState<{ sim: SimulationResult; at: string } | null>(null);
  const [scenarioId, setScenarioId] = useState<number | null>(null);
  const [weather, setWeather] = useState<WeatherSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [aiBrief, setAiBrief] = useState<AiBrief | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const runSeq = useRef(0);

  useEffect(() => {
    let cancelled = false;
    setMode('connecting');
    setError(null);
    setReady(false);
    setCity(null);
    setWards([]);
    setFacilities(null);
    setBasemap(null);
    setLive(null);
    setScenarioId(null);
    setAiBrief(null);
    (async () => {
      try {
        const resolvedCityId = await resolveCityId(cityId);
        const [wardPayload, infraPayload, weatherPayload] = await Promise.all([
          sutradharApi.getWards(resolvedCityId),
          sutradharApi.getCityInfrastructure(resolvedCityId),
          sutradharApi.getWeather(resolvedCityId).catch(() => null),
        ]);
        if (cancelled) return;
        setCity(wardPayload.city);
        setWards(wardPayload.wards);
        const projection = buildProjection(wardPayload.wards);
        setFacilities(projectFacilities(infraPayload.infrastructure, projection));
        setBasemap(buildBasemap(projection));
        setWeather(normaliseWeather(weatherPayload));
        setReady(true);
      } catch (err) {
        if (cancelled) return;
        setMode('local');
        setError(describeError(err));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [attempt, cityId]);

  useEffect(() => {
    if (!ready) return;
    const runId = ++runSeq.current;
    setPending(true);
    const timer = setTimeout(async () => {
      try {
        const { scenarioId: nextId, results } = await runScenario(params, cityId);
        if (runId !== runSeq.current) return;
        rememberScenario(nextId);
        setScenarioId(nextId);
        setLive({ sim: adaptResult(results, params, wards), at: new Date().toISOString() });
        setAiBrief(null);
        setMode('live');
        setError(null);
      } catch (err) {
        if (runId !== runSeq.current) return;
        setLive(null);
        setMode('local');
        setError(describeError(err));
      } finally {
        if (runId === runSeq.current) setPending(false);
      }
    }, 650);
    return () => clearTimeout(timer);
  }, [params, ready, wards, cityId]);

  const generateAIBrief = useCallback(async (): Promise<AiBrief | null> => {
    if (!scenarioId) return null;
    setAiLoading(true);
    try {
      const response = await sutradharApi.generateAIResponse(scenarioId);
      const brief: AiBrief = {
        source: response.source,
        model: response.model,
        summary: response.ai_response.executive_summary,
        findings: response.ai_response.critical_findings,
        updatedAt: new Date().toISOString(),
      };
      setAiBrief(brief);
      return brief;
    } finally {
      setAiLoading(false);
    }
  }, [scenarioId]);

  const retry = useCallback(() => {
    cityIdCache = null;
    setReady(false);
    setAttempt((n) => n + 1);
  }, []);

  return {
    sim: live && !pending ? live.sim : localSim,
    facilities,
    basemap,
    mode,
    pending,
    city,
    scenarioId,
    weather,
    error,
    lastSync: live?.at ?? null,
    aiBrief,
    aiLoading,
    retry,
    generateAIBrief,
  };
}
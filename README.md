# SUTRADHAR AI — Cascading Crisis Intelligence Platform

SUTRADHAR AI is a decision-support prototype for city resilience. It simulates an extreme-heat event and models how disruption cascades through electricity, water and healthcare infrastructure, then produces ward-level impact analysis, resource allocation and AI-written recommendations.

This repository contains:

- **`sutradhar_backend/`** — the complete Django + Django REST Framework backend described in the technical specification (MVP 1.0).
- **`sutradhar_frontend/`** — the React/Vite dashboard (renders the digital twin from the API, with a local fallback model) plus a fully typed API client (`src/api/sutradhar.ts`) for consuming the backend.

> **Geography is real, impacts are modelled.** The digital twin uses the real Greater Chennai Corporation 2018 ward boundaries (200 wards, DataMeet), heat-island and social-vulnerability indicators sampled from the public Chennai Urban Heat Risk analysis grid, and hospital/substation/water/cooling assets compiled from OpenStreetMap. Simulation outputs remain **modelled estimates, not official predictions, warnings or emergency instructions**.

---

## 1. Architecture

```
React dashboard (Vite)
        │  /api → Vite dev proxy
        ▼
Django REST Framework  (/api/v1/)
        ├── Accounts            JWT auth, roles, profile
        ├── Cities              cities, wards, resources, weather proxy
        ├── Infrastructure      assets, dependencies, inventory (read-only)
        ├── Scenarios           create / list / retrieve scenarios
        ├── Simulation          deterministic engine (NetworkX cascade)
        ├── Optimisation        greedy emergency resource allocation
        ├── AI Engine           Gemini response planner + deterministic fallback
        └── Comparisons         baseline vs intervention, zero-safe
        ▼
PostgreSQL (SQLite fallback for local dev)
```

**Core principle:** the simulation engine is deterministic and independent of Gemini. Gemini only explains numbers the engine already calculated; it never invents simulation values. If Gemini is unavailable, the API returns a deterministic fallback summary and the rest of the platform keeps working.

### Simulation stages

1. Heat stress score — temperature impact × duration factor × ward vulnerability factor.
2. Electricity disruption — heat-driven demand vs derated supply/demand headroom.
3. Water availability — power availability × pump availability × heat demand.
4. Healthcare pressure — capacity-weighted backup-power coverage vs heat demand.
5. Cascade propagation over the dependency graph — damped noisy-OR aggregation, bounded 0–100, convergence threshold and iteration cap.
6. Ward impacts, population exposure (rounded to the nearest 100), risk classification and critical infrastructure.
7. Overall severity = weighted sector scores (heat 20 / electricity 30 / water 25 / healthcare 25).

All thresholds and weights live in `SIMULATION_CONFIG` in `sutradhar_backend/config/settings.py` and are configurable.

---

## 2. Backend setup

Requirements: Python 3.11+ (3.12 recommended), and PostgreSQL for production (SQLite works locally out of the box).

```bash
cd sutradhar_backend

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env      # edit as needed; SQLite is used when DATABASE_URL is empty

python manage.py migrate
python manage.py seed_real_data     # real Chennai GCC wards + OSM assets (recommended)
# python manage.py seed_demo_data   # small synthetic alternative (8 wards)
python manage.py runserver
```

To replace the modelled ward populations with WorldPop's gridded estimates (optional, needs `rasterio`):

```bash
pip install rasterio
python manage.py seed_worldpop --list    # show the India population rasters the REST API offers
python manage.py seed_worldpop --apply   # download newest raster, sum cells per ward
```

The API is served at `http://127.0.0.1:8000/`.

### Environment variables (`sutradhar_backend/.env`)

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Secret key — set a long random value in production |
| `DJANGO_DEBUG` | `True` for local development, `False` in production |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames |
| `DATABASE_URL` | PostgreSQL URL. Empty → local SQLite |
| `CORS_ALLOWED_ORIGINS` | Frontend origins allowed to call the API |
| `THROTTLE_SIMULATION` / `THROTTLE_AI` | Scoped rate limits for expensive endpoints |
| `GEMINI_API_KEY` | Optional. Without it, AI endpoints return deterministic fallback summaries |
| `GEMINI_MODEL` | Gemini model name (default `gemini-2.0-flash`) |

### Reference data

`seed_real_data` loads the bundled `apps/seed/data/chennai_real.json` fixture and is idempotent:

```bash
python manage.py seed_real_data                   # 200 wards + 47 assets (safe to re-run)
python manage.py seed_real_data --reset-scenarios # also delete existing Chennai scenarios
python manage.py seed_real_data --data path.json  # load another city fixture (any state)
```

It seeds Greater Chennai Corporation (2011 population 6.7M) with:

| Dataset | Source | Notes |
| --- | --- | --- |
| 200 ward boundaries, zones | DataMeet `Municipal_Spatial_Data` (GCC 2018 delimitation) | Official 2018 wards are unnamed, so wards are labelled `Ward N` with their real zone name |
| Heat island (SUHII °C), social vulnerability (SoVI), density | Chennai Urban Heat Risk ArcGIS analysis grid (public) | Sampled per ward centroid; inverse-distance weighted where the grid ends. Analytical estimates |
| Hospitals, substations, water pumps, cooling centres | OpenStreetMap (Overpass) | Real named facilities with modelled capacity/criticality |
| Map basemap | MapTiler XYZ raster tiles (`VITE_MAPTILER_KEY`) | Free-tier tiles covering the full map canvas at ≥848×1264 px native; static atlas image is the fallback |
| Population, demographics | WorldPop REST (optional) or calibrated to GCC 2011 total | `seed_worldpop --apply` sums real WorldPop grid cells per ward; otherwise the distribution is modelled |

### WorldPop population (optional)

WorldPop publishes gridded population counts (CC BY 4.0) through the REST catalogue at
`https://www.worldpop.org/rest/data`. `seed_worldpop` queries that catalogue, picks the newest
India `ppp` GeoTIFF (preferring the 1 km product), caches it under `apps/seed/data/cache/`
(gitignored), and sums raster cells inside each of the 200 real ward polygons:

```bash
python manage.py seed_worldpop --list                    # catalogue only, no download
python manage.py seed_worldpop --apply                   # download + zonal stats + DB update
python manage.py seed_worldpop --apply --year 2020       # pin a release year
python manage.py seed_worldpop --apply --raster path.tif # use an existing GeoTIFF
```

The command updates `Ward.population`, recomputes `Ward.population_density` from real polygon
areas, and sets `City.population` to the ward total. `rasterio` is only needed for `--apply`;
without it the command still discovers and prints the dataset URL. Running `seed_real_data`
again restores the reference (modelled) populations.

### Adding another city (Indore preset)

Only Chennai is bundled, so the header city selector shows a single entry until a second
fixture is seeded. `build_city_dataset` assembles a same-schema fixture for another
corporation from real sources:

```bash
python manage.py build_city_dataset                      # Indore: 85 wards, 2024 delimitation
python manage.py seed_real_data --data apps/seed/data/indore_real.json
python manage.py seed_worldpop --city Indore --apply     # optional: real gridded population
```

| Layer | Source | Notes |
| --- | --- | --- |
| 85 ward boundaries, names | Local Government Directory 2024 delimitation via Bharatlas (CC0, sourced from OpenCity / Oorvani) | Official transliterated ward names; the extract has no zone table, so the zone label is the corporation name |
| Heat island | Open-Meteo ERA5 archive (pre-monsoon daily-maximum mean, 2019–2024) | Ward value minus the median of eight rural reference points around the city bbox — reanalysis air temperature, not satellite SUHII |
| Hospitals, substations, water works, community centres | OpenStreetMap via Overpass (ODbL) | Capacity/criticality inferred from OSM tags |
| Population | Census 2011 city total split by ward area | `seed_worldpop --city Indore --apply` replaces the split with gridded counts |
| Vulnerability, demographic shares | Population-density + hospital-access percentiles | Analytical estimates derived from the real layers above |

`build_city_dataset` calls Overpass and Open-Meteo, so run it when you are ready to hit
those services; raw responses are cached in `apps/seed/data/cache/` (gitignored) and reruns
reuse them (`--refresh` forces new downloads, `--skip-assets` reuses the cached asset list).
For a different city pass `--wards <geojson-or-url> --city … --state … --city-population …`;
`--climate-file` accepts precomputed `{"wards": {"W-001": 1.8, …}}` heat deltas instead.

The seed prints its provenance. A small synthetic alternative remains available for offline demos:

```bash
python manage.py seed_demo_data            # 8 wards, 20 assets — idempotent
python manage.py seed_demo_data --reset    # wipe demo data and rebuild
python manage.py seed_demo_data --skip-scenarios
```

**Demo accounts** (synthetic — change before any real deployment):

| Username | Password | Role |
| --- | --- | --- |
| `demo_admin` | `Sutradhar@123` | ADMIN |
| `demo_authority` | `Sutradhar@123` | CITY_AUTHORITY |
| `demo_analyst` | `Sutradhar@123` | ANALYST |
| `demo_viewer` | `Sutradhar@123` | VIEWER |

The dashboard opens on a sign-in screen listing these four roles; picking one prefills the
credentials and the session uses a real backend JWT (the client refreshes it automatically).
The header shows the signed-in user and role with a sign-out control, plus a city selector once
more than one city is seeded. An "Offline demo" link starts the dashboard on the local model
without any backend session.

Read endpoints are public to authenticated users; writes require ANALYST, CITY_AUTHORITY or ADMIN.

---

## 3. API overview

Base URL: `/api/v1/`

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health/` | Service and database health |
| POST | `/auth/register/` | Register (returns JWT pair). ADMIN cannot self-register |
| POST | `/auth/login/` | Obtain access + refresh tokens |
| POST | `/auth/refresh/` | Refresh access token |
| GET / PATCH | `/auth/profile/` | Current user profile |
| GET | `/cities/` | List cities |
| GET | `/cities/{id}/` | City detail |
| GET | `/cities/{id}/wards/` | Wards for a city |
| GET | `/cities/{id}/infrastructure/` | Infrastructure for a city |
| GET | `/cities/{id}/dependencies/` | Dependency edges |
| GET | `/cities/{id}/dependency-graph/` | Graph nodes + edges |
| GET | `/cities/{id}/resources/` | Resource inventory |
| GET | `/cities/{id}/weather/?lat=&lon=` | Open-Meteo proxy (graceful failure) |
| GET | `/infrastructure/` | List infrastructure (filter by city, ward, type) |
| GET | `/infrastructure/{id}/` | Asset detail with incoming/outgoing dependencies |
| GET | `/infrastructure/types/` | Supported infrastructure types |
| POST | `/scenarios/` | Create a scenario |
| GET | `/scenarios/` | List scenarios |
| GET | `/scenarios/{id}/` | Scenario with latest result |
| DELETE | `/scenarios/{id}/` | Delete scenario (editor roles) |
| POST | `/scenarios/{id}/run/` | Execute deterministic simulation |
| GET | `/scenarios/{id}/results/` | Full simulation payload |
| GET | `/scenarios/{id}/impact-analysis/` | Impact insight summary |
| GET | `/scenarios/{id}/ward-impacts/` | Ward-level scores + classification |
| GET | `/scenarios/{id}/cascading-pathways/` | Key cascade chains |
| POST | `/scenarios/{id}/optimise-resources/` | Greedy resource allocation |
| GET | `/scenarios/{id}/interventions/` | Allocated interventions |
| POST | `/scenarios/{id}/generate-response/` | Gemini (or fallback) narrative report |
| GET | `/scenarios/{id}/ai-response/` | Latest AI report |
| POST | `/scenarios/compare/` | Compare two scenarios (zero-safe reductions) |

Interactive documentation:

- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- OpenAPI schema: `http://127.0.0.1:8000/api/schema/`

Error responses use a consistent envelope:

```json
{ "success": false, "error": { "code": "validation_error", "message": "...", "details": {} } }
```

### Example workflow

```bash
# 1. Log in
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"demo_analyst","password":"Sutradhar@123"}'

# 2. List cities to find the seeded city id
curl -s http://127.0.0.1:8000/api/v1/cities/ -H "Authorization: Bearer <ACCESS>"

# 3. Create a scenario (use the access token from step 1 and the city id from step 2)
curl -s -X POST http://127.0.0.1:8000/api/v1/scenarios/ \
  -H "Authorization: Bearer <ACCESS>" -H "Content-Type: application/json" \
  -d '{"city_id":<CITY_ID>,"name":"Heat spike","temperature":47,"duration_days":3,
       "heat_severity":"EXTREME","power_disruption_percentage":20,
       "water_reduction_percentage":10,"hospital_capacity_reduction_percentage":5}'

# 4. Run, optimise, explain (use the scenario_id returned in step 3)
curl -s -X POST http://127.0.0.1:8000/api/v1/scenarios/<SCENARIO_ID>/run/                -H "Authorization: Bearer <ACCESS>"
curl -s -X POST http://127.0.0.1:8000/api/v1/scenarios/<SCENARIO_ID>/optimise-resources/" -H "Authorization: Bearer <ACCESS>"
curl -s -X POST http://127.0.0.1:8000/api/v1/scenarios/<SCENARIO_ID>/generate-response/"  -H "Authorization: Bearer <ACCESS>"
```

---

## 4. Frontend

```bash
# from the repository root
cd sutradhar_frontend
npm install
npm run dev       # http://localhost:5173
npm run typecheck
npm run build
```

The dashboard resolves the city from the API, projects the real 200-ward GeoJSON boundaries into the map, and layers the OpenStreetMap assets on top. With `VITE_MAPTILER_KEY` set (see `sutradhar_frontend/.env.example`), the map background is assembled from free-tier MapTiler XYZ raster tiles (`/maps/{style}/256/{z}/{x}/{y}.png`) covering the full map canvas; the tile zoom is chosen so the mosaic rasterises to at least 848×1264 px. Without a key — or if any tile fails — it falls back to the bundled static atlas image. If the backend is unreachable it falls back to a small local model labelled "Local demo". To call the API directly, use the typed client in `sutradhar_frontend/src/api/sutradhar.ts`:

```ts
import { sutradharApi } from '@/api/sutradhar';

await sutradharApi.login('demo_analyst', 'Sutradhar@123');
const cities = await sutradharApi.listCities();
const run = await sutradharApi.runSimulation(scenarioId);
const ai = await sutradharApi.generateAIResponse(scenarioId);
```

The client stores JWTs in `localStorage` (`sutradhar.access` / `sutradhar.refresh`) and transparently retries once after a 401 via `/auth/refresh/`. Set `VITE_API_BASE_URL` (see `sutradhar_frontend/.env.example`) if the API is not behind the Vite `/api` proxy configured in `sutradhar_frontend/vite.config.ts`.

---

## 5. Tests

```bash
cd sutradhar_backend
python manage.py test
```

The suite covers the heat model, electricity/water/healthcare models, cascade propagation, impact analysis, resource optimisation (inventory caps, priority ordering), AI payload validation, comparison math (including zero baselines), auth, RBAC and end-to-end API flows — **81 tests**.

---

## 6. Deployment (Google Cloud Run)

A `Dockerfile` and `Procfile` are included.

```bash
cd sutradhar_backend

gcloud builds submit --tag gcr.io/<PROJECT_ID>/sutradhar-ai
gcloud run deploy sutradhar-ai \
  --image gcr.io/<PROJECT_ID>/sutradhar-ai \
  --platform managed --region asia-south1 \
  --allow-unauthenticated \
  --set-env-vars DJANGO_DEBUG=False,DJANGO_ALLOWED_HOSTS=<your-host> \
  --set-secrets DJANGO_SECRET_KEY=<secret>,DATABASE_URL=<secret>,GEMINI_API_KEY=<secret>
```

Use a managed PostgreSQL instance (e.g. Cloud SQL) for `DATABASE_URL`, run `python manage.py migrate` as a release step, and serve static files via WhiteNoise (already configured). For production, set `CORS_ALLOW_ALL_ORIGINS=False` and list explicit origins.

---

## 7. Repository layout

```
.
├── sutradhar_frontend/                 React dashboard (Vite + TypeScript)
│   ├── src/
│   │   ├── api/sutradhar.ts            Typed backend API client with JWT refresh
│   │   ├── data/model.ts               Standalone local demonstration model
│   │   └── views/                      Dashboard views
│   ├── public/                         Static assets (offline atlas basemap)
│   ├── vite.config.ts                  Dev proxy /api → 127.0.0.1:8000
│   ├── .env.example                    Frontend env (VITE_API_BASE_URL, VITE_MAPTILER_KEY)
│   └── package.json
├── sutradhar_backend/
│   ├── config/                   Settings, root URLs
│   ├── apps/
│   │   ├── accounts/             User model, JWT auth, roles
│   │   ├── cities/               City, Ward, weather proxy
│   │   ├── infrastructure/       Assets, dependencies, inventory
│   │   ├── scenarios/            Scenario + result models, serializers
│   │   ├── simulation/           Heat/sector models, NetworkX engine, API
│   │   ├── optimisation/         Greedy resource allocator
│   │   ├── ai_engine/            Gemini client, validation, fallback
│   │   ├── comparisons/          What-if comparison service
│   │   ├── seed/                 seed_real_data (Chennai GCC fixture) + seed_demo_data
│   │   └── common/               Errors, permissions, utils, logging
│   ├── Dockerfile / Procfile     Cloud Run deployment
│   └── requirements.txt
├── .gitignore
└── README.md
```

---

## 8. Scope and limitations

- This is an **MVP decision-support prototype**, not an official emergency warning system.
- Ward boundaries, zones and named assets are real reference data; heat/vulnerability indicators are sampled from a public analysis grid; asset capacity/criticality and all impact scores are **modelled estimates**. Ward populations come from WorldPop gridded counts when `seed_worldpop --apply` has run, otherwise from a modelled distribution.
- The engine is rule-based and deterministic for transparency; it is not a calibrated meteorological, engineering or epidemiological model.
- Population exposure is a modelled estimate rounded to the nearest 100, not a headcount; with WorldPop applied the population base is real but the exposure share is simulated.
- Resource allocation is a transparent greedy heuristic, not a proven optimum.
- AI output is explanatory only and is validated before being returned; it never replaces calculated values.
- Weather from Open-Meteo is real data when available, but is clearly separate from synthetic infrastructure and user-defined scenario parameters."# SutraDhar_AI" 

"""Build a real city reference fixture for `seed_real_data` from open sources.

Example (Indore, the bundled default):

    python manage.py build_city_dataset

Then load it and, optionally, replace the modelled population split:

    python manage.py seed_real_data --data apps/seed/data/indore_real.json
    python manage.py seed_worldpop --city Indore --apply
"""

import json
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.seed import city_builder

DEFAULT_WARDS_URL = "https://data.bharatlas.com/admin/wards-indore/wards_indore.geojson"
DEFAULT_CENSUS_POPULATION = 1994397  # Census 2011, Indore Municipal Corporation
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
CACHE_DIR = DATA_DIR / "cache"


class Command(BaseCommand):
    help = (
        "Assemble a seed_real_data JSON fixture for a city from real sources: "
        "LGD/Bharatlas ward boundaries, OpenStreetMap assets (Overpass) and "
        "Open-Meteo ERA5 heat deltas."
    )

    def add_arguments(self, parser):
        parser.add_argument("--wards", default=DEFAULT_WARDS_URL, help="Ward GeoJSON path or URL.")
        parser.add_argument("--city", default="Indore")
        parser.add_argument("--state", default="Madhya Pradesh")
        parser.add_argument("--country", default="India")
        parser.add_argument("--zone-name", help="Ward zone label; defaults to '<City> Municipal Corporation'.")
        parser.add_argument("--zone-code", help="Short zone code; defaults to the city initials.")
        parser.add_argument(
            "--city-population",
            type=int,
            default=DEFAULT_CENSUS_POPULATION,
            help="City total used when --population-raster is not supplied (Census 2011 for Indore).",
        )
        parser.add_argument(
            "--population-raster",
            type=Path,
            help="WorldPop GeoTIFF; sums real gridded counts per ward instead of an area split.",
        )
        parser.add_argument(
            "--climate-file",
            type=Path,
            help=(
                "JSON mapping ward_code -> heat-island delta (°C) to skip the Open-Meteo "
                "request, e.g. {\"wards\": {\"W-001\": 1.8, ...}}."
            ),
        )
        parser.add_argument("--out", type=Path, help="Output fixture path (default apps/seed/data/<city>_real.json).")
        parser.add_argument("--refresh", action="store_true", help="Ignore cached ward/asset downloads.")
        parser.add_argument(
            "--skip-assets",
            action="store_true",
            help="Skip the Overpass request and reuse the cached asset list if present.",
        )

    def handle(self, *args, **options):
        city_name: str = options["city"]
        slug = city_name.lower().replace(" ", "_")
        zone_name = options["zone_name"] or f"{city_name} Municipal Corporation"
        parts = city_name.split()
        zone_code = options["zone_code"] or (
            "".join(part[0] for part in parts).upper() if len(parts) > 1 else city_name[:3].upper()
        )
        out_path = Path(options["out"]) if options["out"] else (DATA_DIR / f"{slug}_real.json")
        climate_file = Path(options["climate_file"]) if options["climate_file"] else None
        population_raster = Path(options["population_raster"]) if options["population_raster"] else None
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

        wards_payload = self._load_wards(options["wards"], slug, options["refresh"])
        wards = city_builder.normalize_wards(wards_payload, zone_name, zone_code)
        self.stdout.write(f"Wards: {len(wards)} from {options['wards']}")

        assets = self._load_assets(wards, slug, options["refresh"], options["skip_assets"])
        self.stdout.write(f"Assets: {len(assets)}")

        heat = self._load_heat(wards, climate_file)

        if population_raster:
            populations = city_builder.raster_populations(population_raster, wards)
            population_source = f"WorldPop gridded counts ({population_raster.name})"
        else:
            populations = city_builder.allocate_by_area(wards, options["city_population"])
            population_source = (
                f"Census 2011 city total ({options['city_population']:,}) distributed by ward area; "
                "run seed_worldpop --apply for gridded counts"
            )

        city_builder.build_metrics(wards, assets, heat, populations)

        weights = [max(ward["area_km2"], 0.1) for ward in wards]
        latitude = sum(w["centroid"][1] * weight for w, weight in zip(wards, weights)) / sum(weights)
        longitude = sum(w["centroid"][0] * weight for w, weight in zip(wards, weights)) / sum(weights)
        total_population = sum(ward["population"] for ward in wards)

        city = {
            "name": city_name,
            "state": options["state"],
            "country": options["country"],
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "population": total_population,
            "description": (
                f"{zone_name} digital twin: {len(wards)} wards of the official 2024 delimitation "
                f"(Local Government Directory, via Bharatlas/OpenCity). Heat island is the pre-monsoon "
                f"ERA5 daily-maximum temperature delta against rural reference points (Open-Meteo); "
                f"vulnerability combines real population density with hospital access; hospitals, "
                f"substations, water works and community centres come from OpenStreetMap. "
                f"Per-ward demographic shares and asset capacities are analytical estimates."
            ),
            "is_synthetic": False,
        }

        provenance = {
            "generated": time.strftime("%Y-%m-%d"),
            "boundaries": {
                "source": f"Local Government Directory 2024 ward delimitation — {city_name}",
                "url": options["wards"],
                "license": "CC0-1.0 (Bharatlas, sourced from OpenCity / Oorvani Foundation)",
            },
            "heat_vulnerability_population": {
                "source": "Open-Meteo ERA5 archive — pre-monsoon (Mar–Jun) mean daily Tmax, 2015–2024",
                "url": city_builder.CLIMATE_URL,
                "method": (
                    "Heat island = ward mean minus the median of eight rural reference points "
                    "around the city bbox. Vulnerability = 0.55 × population-density percentile + "
                    "0.45 × distance-to-nearest-hospital percentile. Elderly, outdoor-worker and "
                    "cooling-access shares are derived from the vulnerability score for simulation use. "
                    f"Population: {population_source}."
                ),
            },
            "assets": {
                "source": "OpenStreetMap via Overpass API",
                "url": city_builder.OVERPASS_URL,
                "license": "ODbL 1.0",
            },
            "notes": [
                "Ward names come from the LGD extract; no ward-level census tables are bundled.",
                "Capacity, criticality and backup for assets are estimated from OSM categories and tags.",
                "The heat layer is reanalysis air temperature (not satellite SUHII) and underestimates paving-driven surface heat.",
            ],
        }

        fixture = city_builder.assemble_fixture(
            city=city,
            wards=city_builder.fixture_wards(wards),
            assets=assets,
            dependencies=city_builder.build_dependencies(assets),
            resources=city_builder.build_resources(len(wards)),
            provenance=provenance,
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(fixture, indent=2), encoding="utf-8")

        heat_values = [ward["heat_island"] for ward in wards]
        self.stdout.write(self.style.SUCCESS(f"Fixture written to {out_path}"))
        self.stdout.write(
            f"City: {city['name']}, {city['state']} | population: {total_population:,} | "
            f"wards: {len(wards)} | assets: {len(assets)} | dependencies: {len(fixture['dependencies'])}"
        )
        self.stdout.write(
            f"Heat island: {min(heat_values):.1f}–{max(heat_values):.1f} °C "
            f"(mean {sum(heat_values) / len(heat_values):.1f})"
        )
        self.stdout.write("Next:")
        self.stdout.write(f"  python manage.py seed_real_data --data {out_path}")
        self.stdout.write(f"  python manage.py seed_worldpop --city {city['name']} --apply")

    # ------------------------------------------------------------ sources

    def _load_wards(self, source: str, slug: str, refresh: bool):
        if source.startswith(("http://", "https://")):
            cache = CACHE_DIR / f"wards_{slug}.geojson"
            if cache.exists() and not refresh:
                self.stdout.write(f"Using cached wards: {cache}")
                return json.loads(cache.read_text(encoding="utf-8"))
            payload = city_builder.load_feature_collection(source)
            cache.write_text(json.dumps(payload), encoding="utf-8")
            self.stdout.write(f"Cached wards: {cache}")
            return payload
        return city_builder.load_feature_collection(source)

    def _load_assets(self, wards, slug: str, refresh: bool, skip_assets: bool):
        cache = CACHE_DIR / f"overpass_{slug}.json"
        if cache.exists() and (skip_assets or not refresh):
            self.stdout.write(f"Using cached assets: {cache}")
            return city_builder.assets_from_overpass(
                json.loads(cache.read_text(encoding="utf-8")), wards
            )
        if skip_assets:
            raise CommandError(
                f"--skip-assets was given but no cached Overpass response exists at {cache}."
            )
        bbox = city_builder.city_bbox(wards)
        payload = city_builder.overpass_query(bbox)
        cache.write_text(json.dumps(payload), encoding="utf-8")
        self.stdout.write(f"Cached assets: {cache}")
        return city_builder.assets_from_overpass(payload, wards)

    def _load_heat(self, wards, climate_file: Path | None):
        codes = [ward["ward_code"] for ward in wards]
        if climate_file:
            payload = json.loads(climate_file.read_text(encoding="utf-8"))
            mapping = payload.get("wards", payload)
            missing = [code for code in codes if code not in mapping]
            if missing:
                raise CommandError(f"Climate file is missing {len(missing)} wards, e.g. {missing[:5]}.")
            return {code: round(float(mapping[code]), 1) for code in codes}

        bbox = city_builder.city_bbox(wards)
        points = [ward["centroid"] for ward in wards]
        rural_points = city_builder.rural_reference_points(bbox)
        means = city_builder.fetch_climate_points(points + rural_points)
        ward_means = means[: len(points)]
        rural_means = means[len(points) :]
        if all(value is None for value in ward_means):
            raise CommandError(
                "Open-Meteo returned no temperature series; retry later or supply --climate-file."
            )
        self.stdout.write(
            f"Climate: {len(ward_means)} ward points + {len(rural_means)} rural references (Open-Meteo ERA5)"
        )
        return city_builder.heat_from_climate(wards, ward_means, rural_means)

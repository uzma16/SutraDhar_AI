"""Assemble a `seed_real_data` fixture for another city from open sources.

Pure helpers only (no Django imports) so they can be unit tested offline.
Ward boundaries come from the Local Government Directory extract published by
Bharatlas (CC0, sourced from OpenCity/Oorvani), assets from OpenStreetMap via
Overpass (ODbL), and the heat layer from the Open-Meteo ERA5 archive.
"""

from __future__ import annotations

import json
import math
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from apps.seed.worldpop import polygon_area_km2, ward_populations

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
CLIMATE_URL = "https://archive-api.open-meteo.com/v1/archive"
USER_AGENT = "SutradharCityBuilder/1.0 (crisis-intelligence POC)"

ASSET_TYPES = {
    "HOSPITAL": "Hospital",
    "POWER_SUBSTATION": "Power Substation",
    "WATER_PUMP": "Water Works",
    "COOLING_CENTRE": "Cooling Centre",
}


@dataclass
class WardShape:
    """Minimal ward view for `worldpop.ward_populations` reuse."""

    ward_code: str
    boundary: dict[str, Any]


# ---------------------------------------------------------------- geometry


def _shoelace(ring: list[list[float]]) -> float:
    if len(ring) < 3:
        return 0.0
    area = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        area += x1 * y2 - x2 * y1
    return abs(area) / 2


def open_ring(ring: list[list[float]]) -> list[list[float]]:
    if len(ring) > 1 and ring[0] == ring[-1]:
        return ring[:-1]
    return ring


def largest_ring(geometry: dict[str, Any]) -> list[list[float]]:
    kind = geometry.get("type")
    if kind == "Polygon":
        rings = [geometry.get("coordinates", [])[0] if geometry.get("coordinates") else []]
    elif kind == "MultiPolygon":
        rings = [poly[0] for poly in geometry.get("coordinates", []) if poly]
    else:
        rings = []
    rings = [open_ring(r) for r in rings if len(r) >= 4]
    if not rings:
        raise ValueError(f"Unsupported or empty geometry: {kind}")
    return max(rings, key=_shoelace)


def centroid(ring: list[list[float]]) -> tuple[float, float]:
    """Area-weighted centroid in lon/lat; vertex mean for degenerate rings."""
    ring = open_ring(ring)
    twice_area = 0.0
    cx = 0.0
    cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        cross = x1 * y2 - x2 * y1
        twice_area += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    if abs(twice_area) < 1e-12:
        return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
    return (cx / (3 * twice_area), cy / (3 * twice_area))


def point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    prev = ring[-1]
    for cur in ring:
        if (cur[1] > lat) != (prev[1] > lat):
            slope = (prev[0] - cur[0]) / (prev[1] - cur[1])
            if lon < cur[0] + (lat - cur[1]) * slope:
                inside = not inside
        prev = cur
    return inside


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    radius = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(h))


def _segment_distance(point: list[float], start: list[float], end: list[float]) -> float:
    px, py = point
    ax, ay = start
    bx, by = end
    dx = bx - ax
    dy = by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _rdp(points: list[list[float]], tolerance: float) -> list[list[float]]:
    if len(points) < 3:
        return points
    start, end = points[0], points[-1]
    index = 0
    distance = -1.0
    for i in range(1, len(points) - 1):
        d = _segment_distance(points[i], start, end)
        if d > distance:
            index = i
            distance = d
    if distance <= tolerance:
        return [start, end]
    left = _rdp(points[: index + 1], tolerance)
    right = _rdp(points[index:], tolerance)
    return left[:-1] + right


def simplify_ring(ring: list[list[float]], tolerance: float = 0.0007, max_points: int = 60) -> list[list[float]]:
    ring = open_ring(ring)
    anchor = max(range(len(ring)), key=lambda i: math.hypot(ring[i][0] - ring[0][0], ring[i][1] - ring[0][1]))
    head = ring[: anchor + 1]
    tail = ring[anchor:] + [ring[0]]
    simplified = _rdp(head, tolerance)[:-1] + _rdp(tail, tolerance)[:-1]
    attempts = 0
    while len(simplified) > max_points and attempts < 8:
        tolerance *= 1.6
        simplified = _rdp(head, tolerance)[:-1] + _rdp(tail, tolerance)[:-1]
        attempts += 1
    if len(simplified) < 3:
        return ring
    return [[round(x, 6), round(y, 6)] for x, y in simplified]


# ---------------------------------------------------------------- wards


def load_feature_collection(source: str) -> dict[str, Any]:
    """Load a GeoJSON FeatureCollection from a local path or http(s) URL."""
    if source.startswith(("http://", "https://")):
        import requests

        response = requests.get(source, timeout=120, headers={"User-Agent": USER_AGENT})
        response.raise_for_status()
        return response.json()
    return json.loads(Path(source).read_text(encoding="utf-8"))


def _ward_number(properties: dict[str, Any], fallback: int) -> int:
    for key in ("sourcewardcode", "ward_no", "ward_number", "wardcode", "WardNo", "ward"):
        value = properties.get(key)
        if value in (None, ""):
            continue
        try:
            return int(float(value))
        except (TypeError, ValueError):
            continue
    return fallback


def normalize_wards(payload: dict[str, Any], zone_name: str, zone_code: str) -> list[dict[str, Any]]:
    features = payload.get("features") or []
    if not features:
        raise ValueError("The GeoJSON file has no ward features.")
    wards: list[dict[str, Any]] = []
    seen: set[int] = set()
    for index, feature in enumerate(features, start=1):
        properties = feature.get("properties") or {}
        number = _ward_number(properties, index)
        if number in seen:
            continue
        seen.add(number)
        ring = largest_ring(feature["geometry"])
        lon, lat = centroid(ring)
        wards.append(
            {
                "ward_code": f"W-{number:03d}",
                "name": str(properties.get("ward_lgd_name") or properties.get("name") or f"Ward {number}").strip(),
                "zone_name": zone_name,
                "zone_code": zone_code,
                "ring": simplify_ring(ring),
                "centroid": (lon, lat),
                "area_km2": polygon_area_km2(ring),
            }
        )
    return wards


def city_bbox(wards: Iterable[dict[str, Any]], pad: float = 0.0) -> tuple[float, float, float, float]:
    xs = [point[0] for ward in wards for point in ward["ring"]]
    ys = [point[1] for ward in wards for point in ward["ring"]]
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


def ward_for_point(lon: float, lat: float, wards: list[dict[str, Any]]) -> str | None:
    for ward in wards:
        if point_in_ring(lon, lat, ward["ring"]):
            return ward["ward_code"]
    if not wards:
        return None
    nearest = min(
        wards,
        key=lambda w: haversine_km(lon, lat, w["centroid"][0], w["centroid"][1]),
    )
    return nearest["ward_code"]


# ---------------------------------------------------------------- assets


def overpass_query(bbox: tuple[float, float, float, float], timeout: int = 180) -> dict[str, Any]:
    import requests

    south, west, north, east = bbox[1], bbox[0], bbox[3], bbox[2]
    selector = f"{south},{west},{north},{east}"
    query = f"""
[out:json][timeout:{timeout}];
(
  nwr["amenity"="hospital"]({selector});
  nwr["power"="substation"]({selector});
  nwr["man_made"~"^(water_works|water_tower)$"]({selector});
  nwr["amenity"="community_centre"]({selector});
);
out center tags;
"""
    response = requests.post(
        OVERPASS_URL,
        data={"data": query},
        timeout=timeout + 30,
        headers={"User-Agent": USER_AGENT},
    )
    response.raise_for_status()
    return response.json()


def classify_asset(tags: dict[str, Any]) -> str | None:
    if tags.get("amenity") == "hospital":
        return "HOSPITAL"
    if tags.get("power") == "substation":
        return "POWER_SUBSTATION"
    if tags.get("man_made") in {"water_works", "water_tower"}:
        return "WATER_PUMP"
    if tags.get("amenity") == "community_centre":
        return "COOLING_CENTRE"
    return None


def _int_tag(tags: dict[str, Any], key: str) -> int | None:
    raw = str(tags.get(key) or "").split(";")[0].strip()
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return None


def asset_profile(asset_type: str, tags: dict[str, Any]) -> tuple[float, float, float]:
    """Capacity, criticality and backup percentage from OSM tags (heuristics)."""
    if asset_type == "HOSPITAL":
        beds = _int_tag(tags, "beds")
        capacity = float(beds) if beds else 100.0
        criticality = 92.0 if capacity >= 300 else 85.0 if capacity >= 100 else 78.0
        return capacity, criticality, 70.0
    if asset_type == "POWER_SUBSTATION":
        voltage = _int_tag(tags, "voltage")
        capacity = round(voltage / 10) if voltage else 40
        return float(max(capacity, 10)), 84.0, 45.0
    if asset_type == "WATER_PUMP":
        rated = _int_tag(tags, "capacity")
        return float(rated) if rated else 15.0, 75.0, 35.0
    slots = _int_tag(tags, "capacity")
    return float(slots) if slots else 150.0, 58.0, 20.0


def assets_from_overpass(payload: dict[str, Any], wards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    assets: dict[tuple[str, str], dict[str, Any]] = {}
    for element in payload.get("elements") or []:
        tags = element.get("tags") or {}
        asset_type = classify_asset(tags)
        if asset_type is None:
            continue
        lon = element.get("lon") or (element.get("center") or {}).get("lon")
        lat = element.get("lat") or (element.get("center") or {}).get("lat")
        if lon is None or lat is None:
            continue
        ward_code = ward_for_point(lon, lat, wards)
        if ward_code is None:
            continue
        capacity, criticality, backup = asset_profile(asset_type, tags)
        name = str(tags.get("name") or f"{ASSET_TYPES[asset_type]} {element.get('type', 'node')}/{element.get('id')}").strip()
        key = (name, asset_type)
        if key in assets:
            continue
        assets[key] = {
            "name": name,
            "type": asset_type,
            "lat": round(float(lat), 6),
            "lon": round(float(lon), 6),
            "ward_code": ward_code,
            "capacity": capacity,
            "criticality": criticality,
            "backup": backup,
            "status": "OPERATIONAL",
            "metadata": {
                "source": "OpenStreetMap",
                "source_license": "ODbL 1.0",
                "capacity_note": "estimated from OSM facility category and tags",
                "osm_type": element.get("type"),
                "osm_id": element.get("id"),
            },
        }
    return sorted(assets.values(), key=lambda a: (a["type"], a["name"]))


def build_dependencies(assets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    substations = [a for a in assets if a["type"] == "POWER_SUBSTATION"]
    water = [a for a in assets if a["type"] == "WATER_PUMP"]

    def nearest(asset: dict[str, Any], pool: list[dict[str, Any]]) -> dict[str, Any] | None:
        if not pool:
            return None
        return min(pool, key=lambda p: haversine_km(asset["lon"], asset["lat"], p["lon"], p["lat"]))

    edges: list[dict[str, Any]] = []
    for asset in assets:
        if asset["type"] == "HOSPITAL":
            grid = nearest(asset, substations)
            if grid:
                edges.append(
                    {
                        "source": asset["name"],
                        "target": grid["name"],
                        "type": "ELECTRICITY",
                        "strength": 0.9,
                        "multiplier": 1.35,
                        "description": f"{asset['name']} depends on {grid['name']} for grid power (lifeline loads, ICU, cold chain).",
                    }
                )
            supply = nearest(asset, water)
            if supply:
                edges.append(
                    {
                        "source": asset["name"],
                        "target": supply["name"],
                        "type": "WATER",
                        "strength": 0.8,
                        "multiplier": 1.2,
                        "description": f"{asset['name']} depends on {supply['name']} for water supply and sanitation.",
                    }
                )
        elif asset["type"] == "COOLING_CENTRE":
            grid = nearest(asset, substations)
            if grid:
                edges.append(
                    {
                        "source": asset["name"],
                        "target": grid["name"],
                        "type": "ELECTRICITY",
                        "strength": 0.7,
                        "multiplier": 1.15,
                        "description": f"{asset['name']} depends on {grid['name']} for cooling and lighting during heat alerts.",
                    }
                )
    return edges


# ---------------------------------------------------------------- climate


def rural_reference_points(bbox: tuple[float, float, float, float], pad: float = 0.18) -> list[tuple[float, float]]:
    west, south, east, north = bbox
    mid_x = (west + east) / 2
    mid_y = (south + north) / 2
    return [
        (mid_x, north + pad),
        (east + pad, north + pad),
        (east + pad, mid_y),
        (east + pad, south - pad),
        (mid_x, south - pad),
        (west - pad, south - pad),
        (west - pad, mid_y),
        (west - pad, north + pad),
    ]


def summer_mean_tmax(dates: list[str], values: list[float | None]) -> float | None:
    """Mean daily maximum temperature over the pre-monsoon season (Mar-Jun)."""
    picked = [
        value
        for date, value in zip(dates, values)
        if value is not None and 3 <= int(date[5:7]) <= 6
    ]
    if not picked:
        return None
    return statistics.fmean(picked)


def fetch_climate_points(
    points: list[tuple[float, float]],
    start_date: str = "2019-03-01",
    end_date: str = "2024-06-30",
    chunk_size: int = 25,
) -> list[float | None]:
    """Multi-point ERA5 daily Tmax request, chunked to keep responses small."""
    import requests

    means: list[float | None] = []
    for offset in range(0, len(points), chunk_size):
        chunk = points[offset : offset + chunk_size]
        response = requests.get(
            CLIMATE_URL,
            params={
                "latitude": ",".join(f"{lat:.5f}" for _, lat in chunk),
                "longitude": ",".join(f"{lon:.5f}" for lon, _ in chunk),
                "start_date": start_date,
                "end_date": end_date,
                "daily": "temperature_2m_max",
                "timezone": "Asia/Kolkata",
            },
            timeout=300,
            headers={"User-Agent": USER_AGENT},
        )
        response.raise_for_status()
        payload = response.json()
        records = payload if isinstance(payload, list) else [payload]
        if len(records) != len(chunk):
            raise ValueError(f"Expected {len(chunk)} climate records, received {len(records)}.")
        for record in records:
            daily = record.get("daily") or {}
            means.append(summer_mean_tmax(daily.get("time") or [], daily.get("temperature_2m_max") or []))
        if offset + chunk_size < len(points):
            time.sleep(1.5)
    return means


def heat_from_climate(
    wards: list[dict[str, Any]],
    ward_means: list[float | None],
    rural_means: list[float | None],
    minimum: float = 0.3,
    maximum: float = 6.0,
) -> dict[str, float]:
    rural = [value for value in rural_means if value is not None]
    if not rural:
        raise ValueError("No rural reference temperatures were returned.")
    baseline = statistics.median(rural)
    heat: dict[str, float] = {}
    for ward, mean in zip(wards, ward_means):
        if mean is None:
            raise ValueError(f"No temperature series for {ward['ward_code']}.")
        heat[ward["ward_code"]] = round(min(maximum, max(minimum, mean - baseline)), 1)
    return heat


# ---------------------------------------------------------------- metrics


def _percentiles(values: dict[str, float]) -> dict[str, float]:
    ordered = sorted(values.items(), key=lambda item: item[1])
    if len(ordered) < 2:
        return {key: 0.5 for key, _ in ordered}
    ranks: dict[str, float] = {}
    for position, (key, _) in enumerate(ordered):
        ranks[key] = position / (len(ordered) - 1)
    return ranks


def build_metrics(
    wards: list[dict[str, Any]],
    assets: list[dict[str, Any]],
    heat: dict[str, float],
    populations: dict[str, float],
) -> None:
    """Fill heat, population, density, vulnerability and demographic shares in place."""
    hospitals = [a for a in assets if a["type"] == "HOSPITAL"]
    access: dict[str, float] = {}
    for ward in wards:
        lon, lat = ward["centroid"]
        if hospitals:
            access[ward["ward_code"]] = min(
                haversine_km(lon, lat, h["lon"], h["lat"]) for h in hospitals
            )
        else:
            access[ward["ward_code"]] = 0.0
    density = {
        ward["ward_code"]: populations.get(ward["ward_code"], 0.0) / max(ward["area_km2"], 0.1)
        for ward in wards
    }
    density_rank = _percentiles(density)
    access_rank = _percentiles(access)
    for ward in wards:
        code = ward["ward_code"]
        population = int(round(populations.get(code, 0.0)))
        raw = 100 * (0.55 * density_rank[code] + 0.45 * access_rank[code])
        vulnerability = round(15 + 0.75 * raw, 1)
        ward.update(
            {
                "population": population,
                "population_density": round(density[code], 1),
                "heat_island": heat[code],
                "vulnerability_score": vulnerability,
                "elderly_population_percentage": round(min(18.0, max(5.0, 6 + 0.11 * vulnerability)), 1),
                "outdoor_worker_percentage": round(min(40.0, max(10.0, 12 + 0.24 * vulnerability)), 1),
                "cooling_access_percentage": round(min(70.0, max(20.0, 58 - 0.33 * vulnerability)), 1),
            }
        )


def allocate_by_area(wards: list[dict[str, Any]], total_population: int) -> dict[str, float]:
    area = sum(ward["area_km2"] for ward in wards) or 1.0
    return {
        ward["ward_code"]: total_population * ward["area_km2"] / area
        for ward in wards
    }


def closed_ring(ring: list[list[float]]) -> list[list[float]]:
    return ring if ring[0] == ring[-1] else ring + [ring[0]]


def raster_populations(raster_path: str | Path, wards: list[dict[str, Any]]) -> dict[str, float]:
    shapes = [
        WardShape(
            ward_code=ward["ward_code"],
            boundary={"type": "Polygon", "coordinates": [closed_ring(ward["ring"])]},
        )
        for ward in wards
    ]
    return ward_populations(Path(raster_path), shapes)


# ---------------------------------------------------------------- fixture


def fixture_wards(wards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "ward_code": ward["ward_code"],
            "name": ward["name"],
            "zone_name": ward["zone_name"],
            "zone_code": ward["zone_code"],
            "population": ward["population"],
            "population_density": ward["population_density"],
            "latitude": round(ward["centroid"][1], 6),
            "longitude": round(ward["centroid"][0], 6),
            "vulnerability_score": ward["vulnerability_score"],
            "heat_island": ward["heat_island"],
            "elderly_population_percentage": ward["elderly_population_percentage"],
            "outdoor_worker_percentage": ward["outdoor_worker_percentage"],
            "cooling_access_percentage": ward["cooling_access_percentage"],
            "boundary": {"type": "Polygon", "coordinates": [closed_ring(ward["ring"])]},
        }
        for ward in wards
    ]


def build_resources(ward_count: int) -> list[dict[str, Any]]:
    return [
        {"resource_type": "WATER_TANKER", "available_quantity": max(12, round(ward_count * 0.5)), "unit": "tankers"},
        {"resource_type": "BACKUP_GENERATOR", "available_quantity": max(8, round(ward_count / 3)), "unit": "generators"},
        {"resource_type": "COOLING_CENTRE_SLOTS", "available_quantity": 25 * ward_count, "unit": "slots"},
    ]


def assemble_fixture(
    *,
    city: dict[str, Any],
    wards: list[dict[str, Any]],
    assets: list[dict[str, Any]],
    dependencies: list[dict[str, Any]],
    resources: list[dict[str, Any]],
    provenance: dict[str, Any],
) -> dict[str, Any]:
    return {
        "generated": time.strftime("%Y-%m-%d"),
        "city": city,
        "wards": wards,
        "infrastructure": assets,
        "dependencies": dependencies,
        "resources": resources,
        "provenance": provenance,
    }

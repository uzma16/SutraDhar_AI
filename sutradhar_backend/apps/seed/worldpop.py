"""WorldPop REST API client and ward-level zonal statistics.

WorldPop publishes gridded population counts (CC BY 4.0). The REST catalogue at
https://www.worldpop.org/rest/data lists collections (alias, name, title, desc)
and, per alias, the downloadable datasets. This module discovers the newest
Indian population raster, downloads it once, and sums its cells inside each ward
polygon so the dashboard shows measured population instead of a heuristic.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import requests

REST_ROOT = "https://www.worldpop.org/rest/data"
USER_AGENT = "SUTRADHAR-city-resilience-poc/1.0 (local research use)"
YEAR_RE = re.compile(r"(19|20)\d{2}")


@dataclass(frozen=True)
class WorldPopDataset:
    alias: str
    name: str
    title: str
    download_url: str
    year: int | None
    size_bytes: int | None
    is_1km: bool


def _records(payload: Any) -> list[dict]:
    """WorldPop wraps lists in ``{"data": [...]}``; tolerate bare lists too."""
    if isinstance(payload, dict):
        payload = payload.get("data") or payload.get("results") or payload
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return [payload] if isinstance(payload, dict) else []


def fetch_collections(timeout: int = 45) -> list[dict]:
    response = requests.get(REST_ROOT, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    response.raise_for_status()
    return _records(response.json())


def fetch_datasets(alias: str, iso3: str = "IND", timeout: int = 90) -> list[dict]:
    url = f"{REST_ROOT}/{alias}"
    response = requests.get(
        url, params={"iso3": iso3}, headers={"User-Agent": USER_AGENT}, timeout=timeout
    )
    response.raise_for_status()
    records = _records(response.json())
    if records:
        return records
    # Some deployments reject the filter; retry unfiltered and let the caller sift.
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    response.raise_for_status()
    return _records(response.json())


def population_alias(collections: Iterable[dict]) -> str:
    for record in collections:
        alias = str(record.get("alias") or "").strip()
        name = str(record.get("name") or alias).strip().lower()
        title = str(record.get("title") or "").strip().lower()
        if alias and (name == "pop" or "population" in name or "population" in title):
            return alias
    return "pop"


def _dataset_files(record: dict) -> list[str]:
    origin = "https://www.worldpop.org"

    def absolute(value: Any) -> str | None:
        if not isinstance(value, str) or not value:
            return None
        if value.startswith("http"):
            return value
        if value.startswith("/"):
            return f"{origin}{value}"
        return None

    urls: list[str] = []
    files = record.get("files") or record.get("file") or []
    if isinstance(files, dict):
        files = [files]
    for entry in files:
        if not isinstance(entry, dict):
            continue
        for key in ("url", "path", "link", "download", "file_url"):
            resolved = absolute(entry.get(key))
            if resolved:
                urls.append(resolved)
        resolved = absolute(entry.get("name") or entry.get("filename") or entry.get("file_name"))
        if resolved:
            urls.append(resolved)
    for key in ("url", "download_url", "path"):
        resolved = absolute(record.get(key))
        if resolved:
            urls.append(resolved)
    return urls


def _size_bytes(record: dict) -> int | None:
    files = record.get("files") or []
    if isinstance(files, list):
        for entry in files:
            if isinstance(entry, dict) and isinstance(entry.get("size"), int):
                return entry["size"]
    size = record.get("size")
    return size if isinstance(size, int) else None


def _year_of(record: dict) -> int | None:
    text = f"{record.get('name', '')} {record.get('title', '')}"
    match = YEAR_RE.search(text)
    return int(match.group(0)) if match else None


def _matches_iso3(record: dict, iso3: str) -> bool:
    tagged = str(record.get("iso3") or record.get("country") or "").strip().upper()
    if tagged:
        return tagged in {iso3.upper(), "INDIA"}
    name = str(record.get("name") or "").lower()
    if name.startswith(("ind_", "ind-")):
        return True
    prefix = name.split("_", 1)[0]
    # Family prefixes (pop/ppp/wpgp) carry no country; a 3-letter prefix usually is one.
    return prefix in {"pop", "ppp", "wpgp"} or len(prefix) != 3


def choose_population_dataset(
    records: Iterable[dict],
    iso3: str = "IND",
    year: int | None = None,
    constrained: bool = False,
) -> WorldPopDataset | None:
    candidates: list[WorldPopDataset] = []
    for record in records:
        if not isinstance(record, dict) or not _matches_iso3(record, iso3):
            continue
        name = str(record.get("name") or "")
        title = str(record.get("title") or "")
        haystack = f"{name} {title}".lower()
        if "ppp" not in haystack:
            continue
        is_constrained = "_c_" in haystack or "constrained" in haystack
        if is_constrained != constrained:
            continue
        tif = next((url for url in _dataset_files(record) if url.lower().endswith((".tif", ".tiff"))), None)
        if not tif:
            continue
        candidates.append(
            WorldPopDataset(
                alias=str(record.get("alias") or ""),
                name=name,
                title=title,
                download_url=tif,
                year=_year_of(record),
                size_bytes=_size_bytes(record),
                is_1km="1km" in haystack or "1_km" in haystack,
            )
        )
    if not candidates:
        return None
    if year is not None:
        candidates = [c for c in candidates if c.year == year] or candidates
    # Newest release, and prefer the 1 km product so the download stays small.
    return max(candidates, key=lambda c: (c.year or 0, c.is_1km))


def download(url: str, destination: Path, expected_bytes: int | None = None) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.stat().st_size > 0:
        if expected_bytes is None or destination.stat().st_size == expected_bytes:
            return destination
    with requests.get(url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=300) as response:
        response.raise_for_status()
        total = int(response.headers.get("content-length") or 0)
        written = 0
        with destination.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                handle.write(chunk)
                written += len(chunk)
                if total:
                    pct = min(100, round(written * 100 / total))
                    print(f"\r  downloading {written / 1e6:7.1f} / {total / 1e6:.1f} MB ({pct}%)", end="")
        if total:
            print()
    return destination


def polygon_area_km2(ring: list[list[float]]) -> float:
    """Spherical-belt area of a lon/lat ring, accurate enough for ward density."""
    if len(ring) < 3:
        return 0.0
    lats = [point[1] for point in ring]
    mean_lat = (min(lats) + max(lats)) / 2
    km_per_deg_lat = 110.574
    km_per_deg_lon = 111.32 * math.cos(math.radians(mean_lat))
    area = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        area += (x1 * km_per_deg_lon) * (y2 * km_per_deg_lat) - (x2 * km_per_deg_lon) * (y1 * km_per_deg_lat)
    return abs(area) / 2


def ward_populations(raster_path: Path, wards: Iterable[Any]) -> dict[str, float]:
    """Sum raster cell counts inside each ward polygon (rasterio zonal stats)."""
    import numpy as np
    import rasterio
    from rasterio.features import geometry_mask
    from rasterio.windows import Window, from_bounds, intersection

    totals: dict[str, float] = {}
    with rasterio.open(raster_path) as src:
        raster_window = Window(0, 0, src.width, src.height)
        nodata = src.nodata
        for ward in wards:
            geometry = ward.boundary or {}
            rings = geometry.get("coordinates") or []
            ring = rings[0] if rings else []
            if len(ring) < 3:
                continue
            xs = [point[0] for point in ring]
            ys = [point[1] for point in ring]
            window = from_bounds(min(xs), min(ys), max(xs), max(ys), transform=src.transform)
            window = intersection(window.round_offsets().round_lengths(), raster_window)
            if window.width < 1 or window.height < 1:
                continue
            data = src.read(1, window=window, masked=True)
            values = data.filled(0).astype("float64")
            if nodata is not None:
                values[values == nodata] = 0
            values[~np.isfinite(values)] = 0
            inside = geometry_mask(
                [geometry],
                out_shape=values.shape,
                transform=src.window_transform(window),
                invert=True,
            )
            totals[ward.ward_code] = float(values[inside].sum())
    return totals

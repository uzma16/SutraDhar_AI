"""Replace modelled ward populations with WorldPop gridded estimates.

Usage (run from sutradhar_backend/):
    python manage.py seed_worldpop --list
    python manage.py seed_worldpop --apply

`--list` only queries the REST catalogue (no raster download). `--apply`
downloads the newest India population GeoTIFF (preferring the 1 km product),
sums its cells inside each real GCC ward polygon and writes the totals, so the
dashboard shows WorldPop population instead of the heat-grid heuristic.
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.cities.models import City, Ward
from apps.seed import worldpop

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache"


class Command(BaseCommand):
    help = "Populate ward populations from the WorldPop REST API (zonal raster sums)."

    def add_arguments(self, parser):
        parser.add_argument("--city", default="Chennai", help="City name to update (default: Chennai).")
        parser.add_argument("--alias", default=None, help="WorldPop collection alias (default: discovered).")
        parser.add_argument("--iso3", default="IND", help="Country filter passed to the API (default: IND).")
        parser.add_argument("--year", type=int, default=None, help="Dataset year (default: newest).")
        parser.add_argument("--constrained", action="store_true", help="Use the constrained product.")
        parser.add_argument("--list", action="store_true", help="Print matching datasets and exit.")
        parser.add_argument("--apply", action="store_true", help="Download the raster and update the database.")
        parser.add_argument("--raster", default=None, help="Use a local GeoTIFF instead of downloading.")

    def handle(self, *args, **options):
        city = City.objects.filter(name__icontains=options["city"]).first()
        if city is None and (options["apply"] or options["list"]):
            raise CommandError(f"No city matching {options['city']!r}. Run seed_real_data first.")

        try:
            collections = worldpop.fetch_collections()
        except Exception as exc:  # noqa: BLE001 - surface the API error to the operator
            raise CommandError(f"WorldPop catalogue unreachable: {exc}") from exc

        alias = options["alias"] or worldpop.population_alias(collections)
        self.stdout.write(f"Population collection: {alias}")

        try:
            records = worldpop.fetch_datasets(alias, iso3=options["iso3"])
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"WorldPop dataset listing failed: {exc}") from exc

        if options["list"]:
            for record in records:
                name = record.get("name") or "?"
                title = record.get("title") or ""
                urls = [u.rsplit("/", 1)[-1] for u in worldpop._dataset_files(record)]
                if urls:
                    self.stdout.write(f"  {name:36} {title[:58]:58} {', '.join(urls[:2])}")
            self.stdout.write(f"({len(records)} datasets listed by the API)")
            return

        dataset = worldpop.choose_population_dataset(
            records,
            iso3=options["iso3"],
            year=options["year"],
            constrained=options["constrained"],
        )
        if dataset is None:
            raise CommandError(
                "No India population GeoTIFF matched. Inspect the catalogue with --list."
            )

        size = f"{dataset.size_bytes / 1e6:.1f} MB" if dataset.size_bytes else "size unknown"
        self.stdout.write(
            f"Selected: {dataset.name} ({dataset.title or 'untitled'})"
            f" · year {dataset.year or '?'} · {size}"
        )
        self.stdout.write(f"Raster: {dataset.download_url}")

        if not options["apply"]:
            self.stdout.write(
                "Dry run. Re-run with --apply to download the raster and write ward populations "
                "(requires rasterio: pip install rasterio)."
            )
            return

        if not dataset.is_1km:
            self.stdout.write(
                self.style.WARNING(
                    "Selected raster is not the 1 km product; the download may be large."
                )
            )

        try:
            import rasterio  # noqa: F401
        except ImportError as exc:
            raise CommandError(
                "rasterio is required for zonal statistics. Install it with "
                "`pip install rasterio` (Windows wheels bundle GDAL)."
            ) from exc

        if options["raster"]:
            raster_path = Path(options["raster"])
            if not raster_path.exists():
                raise CommandError(f"Raster not found: {raster_path}")
        else:
            filename = dataset.download_url.rsplit("/", 1)[-1] or f"{dataset.name}.tif"
            raster_path = CACHE_DIR / filename
            if raster_path.exists():
                self.stdout.write(f"Using cached raster: {raster_path}")
            else:
                self.stdout.write(f"Downloading to {raster_path} ...")
                worldpop.download(dataset.download_url, raster_path, dataset.size_bytes)

        wards = list(city.wards.all())
        if not wards:
            raise CommandError("No wards found. Run seed_real_data first.")

        totals = worldpop.ward_populations(raster_path, wards)
        counted = {code: value for code, value in totals.items() if value > 0}
        if not counted:
            raise CommandError(
                "No ward polygon intersected populated raster cells. "
                "Check the dataset year/country or pass --year."
            )

        updated = 0
        with transaction.atomic():
            for ward in wards:
                value = totals.get(ward.ward_code)
                if value is None:
                    continue
                ward.population = int(round(value))
                area = worldpop.polygon_area_km2((ward.boundary or {}).get("coordinates", [[]])[0])
                if area > 0:
                    ward.population_density = round(ward.population / area, 1)
                ward.save(update_fields=["population", "population_density"])
                updated += 1

            city.population = sum(ward.population for ward in wards)
            city.save(update_fields=["population"])

        values = sorted(counted.values())
        median = values[len(values) // 2]
        self.stdout.write(
            self.style.SUCCESS(
                f"Updated {updated}/{len(wards)} wards from WorldPop ({dataset.name}). "
                f"Total {city.population:,} · median ward {median:,.0f}."
            )
        )
        self.stdout.write(
            "Source: WorldPop gridded population (CC BY 4.0). "
            "Re-run seed_real_data later if you want to restore reference populations."
        )

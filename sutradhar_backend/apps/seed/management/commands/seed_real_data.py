import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.cities.models import City, Ward
from apps.infrastructure.models import Dependency, Infrastructure, ResourceInventory

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "chennai_real.json"


class Command(BaseCommand):
    help = (
        "Load the real Greater Chennai reference dataset: 200 GCC ward boundaries, "
        "SUHII heat/vulnerability indicators and OpenStreetMap infrastructure."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--data",
            type=Path,
            help=(
                "Path to a city reference JSON fixture. Defaults to the bundled "
                "Chennai dataset; any fixture with the same schema can be loaded "
                "to add another city/state."
            ),
        )
        parser.add_argument(
            "--reset-scenarios",
            action="store_true",
            help="Delete existing scenarios for the city before loading the new wards.",
        )

    def handle(self, *args, **options):
        data_file = Path(options["data"]) if options["data"] else DATA_FILE
        payload = json.loads(data_file.read_text(encoding="utf-8"))
        city_spec = payload["city"]
        wards_spec = payload["wards"]
        infra_spec = payload["infrastructure"]
        dep_spec = payload["dependencies"]

        with transaction.atomic():
            city, _ = City.objects.update_or_create(
                name=city_spec["name"],
                state=city_spec["state"],
                country=city_spec["country"],
                defaults={
                    "latitude": city_spec["latitude"],
                    "longitude": city_spec["longitude"],
                    "population": city_spec["population"],
                    "description": city_spec["description"],
                    "is_synthetic": False,
                },
            )

            if options["reset_scenarios"]:
                from apps.scenarios.models import Scenario

                Scenario.objects.filter(city=city).delete()

            incoming_assets = {(i["name"], i["type"]) for i in infra_spec}
            for asset in Infrastructure.objects.filter(city=city):
                if (asset.name, asset.infrastructure_type) not in incoming_assets:
                    asset.delete()

            ward_codes = {w["ward_code"] for w in wards_spec}
            city.wards.exclude(ward_code__in=ward_codes).delete()

            wards = {}
            for spec in wards_spec:
                ward, _ = Ward.objects.update_or_create(
                    city=city,
                    ward_code=spec["ward_code"],
                    defaults={
                        "name": spec["name"],
                        "zone_name": spec["zone_name"],
                        "zone_code": spec["zone_code"],
                        "population": spec["population"],
                        "latitude": spec["latitude"],
                        "longitude": spec["longitude"],
                        "boundary": spec["boundary"],
                        "heat_island": spec["heat_island"],
                        "vulnerability_score": spec["vulnerability_score"],
                        "population_density": spec["population_density"],
                        "elderly_population_percentage": spec["elderly_population_percentage"],
                        "outdoor_worker_percentage": spec["outdoor_worker_percentage"],
                        "cooling_access_percentage": spec["cooling_access_percentage"],
                        "is_synthetic": False,
                    },
                )
                wards[ward.ward_code] = ward

            assets = {}
            for spec in infra_spec:
                metadata = {
                    **spec["metadata"],
                    "dataset": f"OpenStreetMap + {city.name} reference dataset",
                }
                asset, _ = Infrastructure.objects.update_or_create(
                    city=city,
                    name=spec["name"],
                    infrastructure_type=spec["type"],
                    defaults={
                        "ward": wards[spec["ward_code"]],
                        "latitude": spec["lat"],
                        "longitude": spec["lon"],
                        "capacity": spec["capacity"],
                        "criticality_score": spec["criticality"],
                        "current_status": spec["status"],
                        "backup_capacity": spec["backup"],
                        "metadata": metadata,
                        "is_synthetic": False,
                    },
                )
                assets[asset.name] = asset

            Dependency.objects.filter(source_infrastructure__city=city).delete()
            dependency_count = 0
            for spec in dep_spec:
                source = assets.get(spec["source"])
                target = assets.get(spec["target"])
                if source is None or target is None:
                    continue
                Dependency.objects.create(
                    source_infrastructure=source,
                    target_infrastructure=target,
                    dependency_type=spec["type"],
                    dependency_strength=spec["strength"],
                    impact_multiplier=spec["multiplier"],
                    description=spec["description"],
                )
                dependency_count += 1

            for spec in payload["resources"]:
                ResourceInventory.objects.update_or_create(
                    city=city,
                    resource_type=spec["resource_type"],
                    defaults={
                        "available_quantity": spec["available_quantity"],
                        "unit": spec["unit"],
                    },
                )

        provenance = payload["provenance"]
        self.stdout.write(self.style.SUCCESS(f"Real reference data loaded for {city.name}."))
        self.stdout.write(
            f"City: {city.name} | population: {city.population:,} | wards: {len(wards)} | "
            f"assets: {len(assets)} | dependencies: {dependency_count}"
        )
        self.stdout.write(f"Boundaries: {provenance['boundaries']['source']}")
        self.stdout.write(f"Heat / vulnerability: {provenance['heat_vulnerability_population']['source']}")
        self.stdout.write(f"Assets: {provenance['assets']['source']} ({provenance['assets']['license']})")
        self.stdout.write(
            "Note: heat/vulnerability derivation is described in the fixture provenance; "
            "asset capacities are estimated from OSM tags."
        )

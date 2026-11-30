import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.cities.models import City, Ward
from apps.infrastructure.models import Dependency, Infrastructure, ResourceInventory
from apps.optimisation.services import optimise_scenario_resources
from apps.scenarios.models import Scenario
from apps.simulation.services import execute_scenario

User = get_user_model()
DATA_FILE = Path(__file__).resolve().parents[2] / "demo_data.json"

WARNING = (
    "All demo city, ward, population and infrastructure values are SYNTHETIC. "
    "Every simulation score is an illustrative model output, not an official prediction."
)


class Command(BaseCommand):
    help = "Seed the synthetic demonstration city, infrastructure, resources and scenarios."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing demo city data (including scenarios) before seeding.",
        )
        parser.add_argument(
            "--skip-scenarios",
            action="store_true",
            help="Seed reference data only and skip running the demo scenarios.",
        )

    def handle(self, *args, **options):
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        city_spec = data["city"]

        with transaction.atomic():
            if options["reset"]:
                existing = City.objects.filter(
                    name=city_spec["name"],
                    state=city_spec["state"],
                    country=city_spec["country"],
                )
                for old_city in existing:
                    # Infrastructure.ward uses PROTECT, so clear assets first.
                    old_city.infrastructure.all().delete()
                existing.delete()
            city = self._seed_city(city_spec)
            wards = self._seed_wards(city, data["wards"])
            infrastructure = self._seed_infrastructure(city, wards, data["infrastructure"])
            dependency_count = self._seed_dependencies(infrastructure, data["dependencies"])
            self._seed_resources(city, data["resources"])
            users = self._seed_users(data["users"])

        scenarios = []
        if not options["skip_scenarios"]:
            scenarios = self._seed_scenarios(
                city, data["scenarios"], users.get("demo_analyst")
            )

        self._report(city, wards, infrastructure, dependency_count, scenarios)
        self.stdout.write(self.style.WARNING(WARNING))

    # ------------------------------------------------------------------
    def _seed_city(self, spec):
        city, _ = City.objects.update_or_create(
            name=spec["name"],
            state=spec["state"],
            country=spec["country"],
            defaults={
                "latitude": spec["latitude"],
                "longitude": spec["longitude"],
                "population": spec["population"],
                "description": spec["description"],
                "is_synthetic": True,
            },
        )
        return city

    def _seed_wards(self, city, specs):
        wards = {}
        for spec in specs:
            ward, _ = Ward.objects.update_or_create(
                city=city,
                ward_code=spec["ward_code"],
                defaults={
                    "name": spec["name"],
                    "population": spec["population"],
                    "latitude": spec["latitude"],
                    "longitude": spec["longitude"],
                    "vulnerability_score": spec["vulnerability_score"],
                    "population_density": spec["population_density"],
                    "elderly_population_percentage": spec["elderly_population_percentage"],
                    "outdoor_worker_percentage": spec["outdoor_worker_percentage"],
                    "cooling_access_percentage": spec["cooling_access_percentage"],
                    "is_synthetic": True,
                },
            )
            wards[ward.ward_code] = ward
        return wards

    def _seed_infrastructure(self, city, wards, specs):
        assets = {}
        for spec in specs:
            asset, _ = Infrastructure.objects.update_or_create(
                city=city,
                name=spec["name"],
                infrastructure_type=spec["infrastructure_type"],
                defaults={
                    "ward": wards[spec["ward_code"]],
                    "latitude": spec["latitude"],
                    "longitude": spec["longitude"],
                    "capacity": spec["capacity"],
                    "criticality_score": spec["criticality_score"],
                    "current_status": spec["current_status"],
                    "backup_capacity": spec["backup_capacity"],
                    "metadata": {
                        "demo_key": spec["key"],
                        "synthetic": True,
                        "data_classification": "illustrative demonstration data",
                    },
                    "is_synthetic": True,
                },
            )
            assets[spec["key"]] = asset
        return assets

    def _seed_dependencies(self, assets, specs):
        for spec in specs:
            Dependency.objects.update_or_create(
                source_infrastructure=assets[spec["source"]],
                target_infrastructure=assets[spec["target"]],
                dependency_type=spec["dependency_type"],
                defaults={
                    "dependency_strength": spec["strength"],
                    "impact_multiplier": spec["multiplier"],
                    "description": spec["description"],
                },
            )
        return len(specs)

    def _seed_resources(self, city, specs):
        for spec in specs:
            ResourceInventory.objects.update_or_create(
                city=city,
                resource_type=spec["resource_type"],
                defaults={
                    "available_quantity": spec["available_quantity"],
                    "unit": spec["unit"],
                },
            )

    def _seed_users(self, specs):
        users = {}
        for spec in specs:
            user, created = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "role": spec["role"],
                    "is_staff": spec.get("is_staff", False),
                    "is_superuser": spec.get("is_superuser", False),
                },
            )
            if created:
                user.set_password(spec["password"])
            user.role = spec["role"]
            user.email = spec["email"]
            user.is_staff = spec.get("is_staff", False)
            user.is_superuser = spec.get("is_superuser", False)
            user.save()
            users[spec["username"]] = user
        return users

    def _seed_scenarios(self, city, specs, created_by):
        scenarios = []
        for spec in specs:
            scenario, _ = Scenario.objects.update_or_create(
                city=city,
                name=spec["name"],
                defaults={
                    "created_by": created_by,
                    "temperature": spec["temperature"],
                    "duration_days": spec["duration_days"],
                    "heat_severity": spec["heat_severity"],
                    "power_disruption_percentage": spec["power_disruption_percentage"],
                    "water_reduction_percentage": spec["water_reduction_percentage"],
                    "hospital_capacity_reduction_percentage": spec[
                        "hospital_capacity_reduction_percentage"
                    ],
                    "scenario_configuration": spec["scenario_configuration"],
                },
            )
            scenario.interventions.all().delete()
            execute_scenario(scenario)
            if spec["key"] == "intervention":
                optimise_scenario_resources(scenario)
                execute_scenario(scenario)
            scenarios.append(scenario)
        return scenarios

    def _report(self, city, wards, infrastructure, dependency_count, scenarios):
        self.stdout.write(self.style.SUCCESS("SUTRADHAR AI demo data seeded."))
        self.stdout.write(
            f"City: {city.name} ({city.state}) | wards: {len(wards)} | "
            f"infrastructure: {len(infrastructure)} | dependencies: {dependency_count}"
        )
        self.stdout.write(
            "Demo logins (synthetic accounts, change before any real deployment):"
        )
        self.stdout.write("  demo_admin / Sutradhar@123 (ADMIN)")
        self.stdout.write("  demo_authority / Sutradhar@123 (CITY_AUTHORITY)")
        self.stdout.write("  demo_analyst / Sutradhar@123 (ANALYST)")
        self.stdout.write("  demo_viewer / Sutradhar@123 (VIEWER)")
        if scenarios:
            labels = ", ".join(f"{s.name} (id={s.id})" for s in scenarios)
            self.stdout.write(f"Demo scenarios simulated: {labels}")
        self.stdout.write(
            "All records are labelled synthetic; re-running this command does not duplicate data."
        )
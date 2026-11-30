import logging

from django.db import transaction

from apps.common.logging import Timer
from apps.infrastructure.models import Dependency
from apps.scenarios.models import SimulationResult

from .engine.simulation_engine import build_simulation

logger = logging.getLogger("sutradhar")


def _city_dict(city) -> dict:
    return {
        "id": city.id,
        "name": city.name,
        "population": city.population,
        "is_synthetic": city.is_synthetic,
    }


def _ward_dict(ward) -> dict:
    return {
        "id": ward.id,
        "name": ward.name,
        "ward_code": ward.ward_code,
        "population": ward.population,
        "vulnerability_score": ward.vulnerability_score,
        "elderly_population_percentage": ward.elderly_population_percentage,
        "outdoor_worker_percentage": ward.outdoor_worker_percentage,
        "cooling_access_percentage": ward.cooling_access_percentage,
    }


def _infrastructure_dict(asset) -> dict:
    return {
        "id": asset.id,
        "name": asset.name,
        "type": asset.infrastructure_type,
        "ward_id": asset.ward_id,
        "ward_code": asset.ward.ward_code,
        "capacity": asset.capacity,
        "criticality_score": asset.criticality_score,
        "backup_capacity": asset.backup_capacity,
        "current_status": asset.current_status,
        "latitude": asset.latitude,
        "longitude": asset.longitude,
    }


def _dependency_dict(dependency) -> dict:
    return {
        "source": dependency.source_infrastructure_id,
        "target": dependency.target_infrastructure_id,
        "dependency_type": dependency.dependency_type,
        "strength": dependency.dependency_strength,
        "multiplier": dependency.impact_multiplier,
        "description": dependency.description,
    }


def _scenario_dict(scenario) -> dict:
    return {
        "temperature": scenario.temperature,
        "duration_days": scenario.duration_days,
        "heat_severity": scenario.heat_severity,
        "power_disruption_percentage": scenario.power_disruption_percentage,
        "water_reduction_percentage": scenario.water_reduction_percentage,
        "hospital_capacity_reduction_percentage": (
            scenario.hospital_capacity_reduction_percentage
        ),
    }


def scenario_interventions(scenario) -> list[dict]:
    if not scenario.applies_interventions:
        return []
    return [
        {
            "ward_id": intervention.ward_id,
            "type": intervention.intervention_type,
            "quantity": intervention.resource_quantity,
        }
        for intervention in scenario.interventions.all()
    ]


def build_payload_for_scenario(scenario) -> dict:
    city = scenario.city
    wards = list(city.wards.all())
    infrastructure = list(
        city.infrastructure.select_related("ward").all()
    )
    dependencies = list(
        Dependency.objects.filter(source_infrastructure__city=city).select_related(
            "source_infrastructure"
        )
    )
    return build_simulation(
        city=_city_dict(city),
        wards=[_ward_dict(w) for w in wards],
        infrastructure=[_infrastructure_dict(a) for a in infrastructure],
        dependencies=[_dependency_dict(d) for d in dependencies],
        scenario=_scenario_dict(scenario),
        interventions=scenario_interventions(scenario),
        scenario_id=scenario.id,
    )


def execute_scenario(scenario) -> SimulationResult:
    """Run the deterministic simulation and persist exactly one result row."""
    with transaction.atomic():
        with Timer("simulation.execute", scenario_id=scenario.id):
            payload = build_payload_for_scenario(scenario)

            SimulationResult.objects.filter(scenario=scenario).delete()
            result = SimulationResult.objects.create(
                scenario=scenario,
                simulation_status=SimulationResult.Status.COMPLETED,
                overall_severity=payload["overall_severity"],
                heat_stress=payload["heat_stress"],
                electricity_impact=payload["sector_impacts"]["electricity"],
                water_impact=payload["sector_impacts"]["water"],
                healthcare_impact=payload["sector_impacts"]["healthcare"],
                population_exposure=payload["population_exposure"],
                vulnerable_population_exposure=payload["vulnerable_population_exposure"],
                results=payload,
                assumptions=payload["assumptions"],
            )
    logger.info(
        "Simulation completed",
        extra={"scenario_id": scenario.id, "result_id": result.id},
    )
    return result
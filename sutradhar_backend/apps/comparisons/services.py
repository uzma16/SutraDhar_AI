"""Baseline vs intervention scenario comparison."""
from apps.common.exceptions import ApiError
from apps.common.utils import percentage, rounded
from apps.infrastructure.models import ResourceInventory

SECTOR_KEYS = ["electricity", "water", "healthcare", "heat"]


def _require_result(scenario, label):
    result = scenario.latest_result
    if result is None:
        raise ApiError(
            f"The {label} scenario has no simulation result. Run both scenarios first.",
            code="result_not_found",
            status_code=400,
            details={"scenario_id": scenario.id, "label": label},
        )
    return result


def _change(baseline: float, intervention: float) -> dict:
    delta = rounded(intervention - baseline)
    reduction = rounded(baseline - intervention)
    return {
        "baseline": rounded(baseline),
        "intervention": rounded(intervention),
        "absolute_change": delta,
        "change_percentage": rounded(percentage(delta, baseline)) if baseline else 0.0,
        "relative_reduction_percentage": (
            rounded(percentage(reduction, baseline)) if baseline else 0.0
        ),
    }


def _resource_utilisation(intervention_scenario) -> dict:
    inventory = {
        record.resource_type: record
        for record in ResourceInventory.objects.filter(city=intervention_scenario.city)
    }
    allocated: dict[str, int] = {}
    for intervention in intervention_scenario.interventions.all():
        allocated[intervention.intervention_type] = (
            allocated.get(intervention.intervention_type, 0)
            + intervention.resource_quantity
        )

    utilisation = {}
    for resource_type, record in inventory.items():
        used = allocated.get(resource_type, 0)
        utilisation[resource_type] = {
            "allocated_quantity": used,
            "available_quantity": record.available_quantity,
            "unit": record.unit,
            "utilisation_percentage": rounded(percentage(used, record.available_quantity)),
            "within_inventory": used <= record.available_quantity,
        }
    for resource_type, used in allocated.items():
        if resource_type not in utilisation:
            utilisation[resource_type] = {
                "allocated_quantity": used,
                "available_quantity": 0,
                "unit": "units",
                "utilisation_percentage": 0.0,
                "within_inventory": False,
            }
    return utilisation


def compare_scenarios(baseline_scenario, intervention_scenario) -> dict:
    if baseline_scenario.id == intervention_scenario.id:
        raise ApiError(
            "Baseline and intervention scenario must be different scenarios.",
            code="invalid_comparison",
            status_code=400,
        )
    if baseline_scenario.city_id != intervention_scenario.city_id:
        raise ApiError(
            "Both scenarios must belong to the same city.",
            code="invalid_comparison",
            status_code=400,
        )

    baseline_result = _require_result(baseline_scenario, "baseline")
    intervention_result = _require_result(intervention_scenario, "intervention")

    baseline_payload = baseline_result.results
    intervention_payload = intervention_result.results
    baseline_sectors = baseline_payload.get("sector_impacts", {})
    intervention_sectors = intervention_payload.get("sector_impacts", {})

    baseline_severity = rounded(baseline_result.overall_severity)
    intervention_severity = rounded(intervention_result.overall_severity)
    reduction = rounded(baseline_severity - intervention_severity)
    reduction_percentage = (
        rounded(percentage(reduction, baseline_severity)) if baseline_severity else 0.0
    )

    sector_comparison = {
        key: _change(baseline_sectors.get(key, 0.0), intervention_sectors.get(key, 0.0))
        for key in SECTOR_KEYS
    }

    intervention_wards = {
        ward["ward_id"]: ward for ward in intervention_payload.get("ward_impacts", [])
    }
    ward_comparison = []
    for baseline_ward in baseline_payload.get("ward_impacts", []):
        comparison_ward = intervention_wards.get(baseline_ward["ward_id"])
        if comparison_ward is None:
            continue
        change = _change(
            baseline_ward["impact_score"], comparison_ward["impact_score"]
        )
        ward_comparison.append(
            {
                "ward_id": baseline_ward["ward_id"],
                "ward_code": baseline_ward["ward_code"],
                "ward_name": baseline_ward["ward_name"],
                **change,
                "baseline_classification": baseline_ward["risk_classification"],
                "intervention_classification": comparison_ward["risk_classification"],
                "exposed_population_baseline": baseline_ward["exposed_population"],
                "exposed_population_intervention": comparison_ward["exposed_population"],
            }
        )
    ward_comparison.sort(key=lambda item: abs(item["absolute_change"]), reverse=True)

    baseline_infra = {asset["id"]: asset for asset in baseline_payload.get("affected_infrastructure", [])}
    intervention_infra = {
        asset["id"]: asset for asset in intervention_payload.get("affected_infrastructure", [])
    }
    resolved = [
        asset for asset_id, asset in baseline_infra.items() if asset_id not in intervention_infra
    ]

    return {
        "baseline_scenario_id": baseline_scenario.id,
        "baseline_scenario_name": baseline_scenario.name,
        "intervention_scenario_id": intervention_scenario.id,
        "intervention_scenario_name": intervention_scenario.name,
        "baseline_severity": baseline_severity,
        "intervention_severity": intervention_severity,
        "modelled_impact_reduction_points": reduction,
        "modelled_impact_reduction_percentage": reduction_percentage,
        "sector_comparison": sector_comparison,
        "ward_comparison": ward_comparison,
        "resource_utilisation": _resource_utilisation(intervention_scenario),
        "critical_infrastructure": {
            "baseline_count": len(baseline_infra),
            "intervention_count": len(intervention_infra),
            "resolved_count": len(resolved),
            "resolved_assets": resolved[:10],
        },
        "population_exposure": _change(
            baseline_result.population_exposure, intervention_result.population_exposure
        ),
        "label": (
            "Modelled improvement under the stated scenario and intervention assumptions. "
            "This is not a guaranteed real-world outcome."
        ),
    }
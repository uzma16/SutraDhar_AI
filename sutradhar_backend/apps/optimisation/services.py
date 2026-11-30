import logging

from django.db import transaction

from apps.common.exceptions import ApiError
from apps.infrastructure.models import ResourceInventory
from apps.scenarios.models import Intervention

from .resource_optimizer import allocate_resources

logger = logging.getLogger("sutradhar")


def _inventory_for_city(city) -> dict[str, int]:
    inventory = {
        ResourceInventory.Type.WATER_TANKER: 0,
        ResourceInventory.Type.BACKUP_GENERATOR: 0,
        ResourceInventory.Type.COOLING_CENTRE_SLOT: 0,
    }
    for record in ResourceInventory.objects.filter(city=city):
        inventory[record.resource_type] = record.available_quantity
    return inventory


def optimise_scenario_resources(scenario) -> dict:
    result = scenario.latest_result
    if result is None:
        raise ApiError(
            "Run the simulation before optimising resources.",
            code="simulation_required",
            status_code=409,
        )

    ward_impacts = result.results.get("ward_impacts", [])
    if not ward_impacts:
        raise ApiError("Simulation result has no ward impacts.", code="invalid_result", status_code=409)

    inventory = _inventory_for_city(scenario.city)
    allocation = allocate_resources(ward_impacts, inventory)

    with transaction.atomic():
        # Idempotent: replace any previous allocation for this scenario.
        Intervention.objects.filter(scenario=scenario).delete()
        rows = [
            Intervention(
                scenario=scenario,
                ward_id=item["ward_id"],
                intervention_type=item["intervention_type"],
                resource_quantity=item["quantity"],
                priority=item["priority"],
                recommendation=item["recommendation"],
                expected_modelled_impact_reduction=item[
                    "expected_modelled_impact_reduction"
                ],
            )
            for item in allocation["allocations"]
        ]
        Intervention.objects.bulk_create(rows)

    logger.info(
        "Resource optimisation completed",
        extra={"scenario_id": scenario.id, "allocations": len(rows)},
    )

    allocated_totals: dict[str, int] = {}
    for item in allocation["allocations"]:
        key = item["intervention_type"]
        allocated_totals[key] = allocated_totals.get(key, 0) + item["quantity"]

    return {
        "allocations": allocation["allocations"],
        "inventory_before": allocation["inventory_before"],
        "inventory_after": allocation["inventory_after"],
        "allocated_totals": allocated_totals,
        "method": "greedy_benefit_per_unit",
        "note": (
            "Allocation uses modelled ward impact, vulnerability and population. "
            "It never exceeds recorded inventory and is illustrative only."
        ),
    }
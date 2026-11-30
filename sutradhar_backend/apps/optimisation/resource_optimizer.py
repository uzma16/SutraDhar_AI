"""Transparent greedy emergency-resource allocation.

This is intentionally a greedy heuristic for the MVP. It can be replaced by
an OR-Tools solver without changing the API contract.

Priority combines the modelled ward impact score with population and social
vulnerability. Each candidate unit is valued by its modelled contribution to
reducing the ward's overall impact score, subject to per-ward caps and the
available inventory.
"""
import math

from django.conf import settings

from apps.common.utils import clamp, rounded

RESOURCE_LABELS = {
    "WATER_TANKER": "water tanker",
    "BACKUP_GENERATOR": "backup generator",
    "COOLING_CENTRE_SLOTS": "cooling-centre slots",
}

SECTOR_WEIGHT_KEYS = {
    "heat": "heat",
    "electricity": "electricity",
    "water": "water",
    "healthcare": "healthcare",
}


def _candidate_units(ward_impact: dict, effects: dict) -> list[dict]:
    units = []
    water_need = ward_impact["water_disruption"]
    if water_need >= 20:
        cap = effects["WATER_TANKER"]["max_units_per_ward"]
        needed = math.ceil((water_need - 20) / 10)
        for _ in range(max(0, min(cap, needed))):
            units.append(
                {
                    "intervention_type": "WATER_TANKER",
                    "quantity": 1,
                    "sector_effects": {"water": effects["WATER_TANKER"]["water"]},
                }
            )

    if ward_impact["electricity_disruption"] >= 25:
        units.append(
            {
                "intervention_type": "BACKUP_GENERATOR",
                "quantity": 1,
                "sector_effects": {
                    "electricity": effects["BACKUP_GENERATOR"]["electricity"],
                    "healthcare": effects["BACKUP_GENERATOR"]["healthcare"],
                },
            }
        )

    heat_need = ward_impact["heat_stress"]
    if heat_need >= 30:
        effect_cfg = effects["COOLING_CENTRE_SLOTS"]
        chunk = effect_cfg["slot_chunk"]
        needed = math.ceil((heat_need - 30) / 15)
        for _ in range(max(0, min(effect_cfg["max_units_per_ward"], needed))):
            units.append(
                {
                    "intervention_type": "COOLING_CENTRE_SLOTS",
                    "quantity": chunk,
                    "sector_effects": {"heat": effect_cfg["heat"] * chunk},
                }
            )
    return units


def _expected_overall_reduction(
    sector_effects: dict, ward_impact: dict, ward_weights: dict
) -> float:
    reduction = sum(
        effect * ward_weights[SECTOR_WEIGHT_KEYS[sector]]
        for sector, effect in sector_effects.items()
    )
    amplified = reduction * (0.85 + clamp(ward_impact["vulnerability_score"]) / 300.0)
    return rounded(amplified)


def build_recommendation(
    intervention_type: str, quantity: int, ward_impact: dict
) -> str:
    if intervention_type == "WATER_TANKER":
        return (
            f"Deploy {quantity} water tanker(s): modelled water disruption is "
            f"{ward_impact['water_disruption']:.0f}/100 with vulnerability at "
            f"{ward_impact['vulnerability_score']:.0f}/100."
        )
    if intervention_type == "BACKUP_GENERATOR":
        return (
            f"Deploy {quantity} backup generator(s): modelled electricity disruption is "
            f"{ward_impact['electricity_disruption']:.0f}/100, putting power-dependent "
            "hospitals and pumping assets at risk."
        )
    return (
        f"Activate {quantity} additional cooling-centre slots: modelled heat stress is "
        f"{ward_impact['heat_stress']:.0f}/100 for {ward_impact['population']:,} residents."
    )


def allocate_resources(
    ward_impacts: list[dict],
    inventory: dict[str, int],
    config: dict | None = None,
    effects: dict | None = None,
) -> dict:
    cfg = config or settings.SIMULATION_CONFIG
    effect_cfg = effects or settings.INTERVENTION_EFFECTS
    ward_weights = cfg["ward_weights"]
    remaining = {key: max(0, int(value)) for key, value in inventory.items()}

    candidates = []
    for ward_impact in ward_impacts:
        if ward_impact["impact_score"] < 20:
            continue
        scale = (ward_impact["population"] / 1000.0) * (
            0.5 + clamp(ward_impact["vulnerability_score"]) / 100.0
        )
        for unit in _candidate_units(ward_impact, effect_cfg):
            reduction = _expected_overall_reduction(
                unit["sector_effects"], ward_impact, ward_weights
            )
            candidates.append(
                {
                    **unit,
                    "ward": ward_impact,
                    # Impact score already encodes vulnerability, exposure and disruption.
                    "benefit": reduction * scale * (ward_impact["impact_score"] / 100.0),
                    "expected_reduction": reduction,
                }
            )

    candidates.sort(key=lambda item: item["benefit"], reverse=True)

    grouped: dict[tuple[int, str], dict] = {}
    for candidate in candidates:
        resource = candidate["intervention_type"]
        quantity = candidate["quantity"]
        if remaining.get(resource, 0) < quantity:
            continue
        remaining[resource] -= quantity
        key = (candidate["ward"]["ward_id"], resource)
        entry = grouped.get(key)
        if entry is None:
            grouped[key] = {
                "ward_id": candidate["ward"]["ward_id"],
                "ward_code": candidate["ward"]["ward_code"],
                "ward_name": candidate["ward"]["ward_name"],
                "priority": candidate["ward"]["risk_classification"],
                "intervention_type": resource,
                "quantity": quantity,
                "expected_modelled_impact_reduction": candidate["expected_reduction"],
                "sector_effects": dict(candidate["sector_effects"]),
            }
        else:
            entry["quantity"] += quantity
            entry["expected_modelled_impact_reduction"] = rounded(
                entry["expected_modelled_impact_reduction"] + candidate["expected_reduction"]
            )
            for sector, effect in candidate["sector_effects"].items():
                entry["sector_effects"][sector] = rounded(
                    entry["sector_effects"].get(sector, 0.0) + effect
                )

    allocations = []
    for entry in grouped.values():
        entry["recommendation"] = build_recommendation(
            entry["intervention_type"],
            entry["quantity"],
            next(
                w
                for w in ward_impacts
                if w["ward_id"] == entry["ward_id"]
            ),
        )
        allocations.append(entry)

    allocations.sort(
        key=lambda item: item["expected_modelled_impact_reduction"], reverse=True
    )
    return {
        "allocations": allocations,
        "inventory_before": {key: max(0, int(value)) for key, value in inventory.items()},
        "inventory_after": remaining,
    }
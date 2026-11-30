"""Electricity disruption model.

Base demand is derived from installed substation capacity. Heat increases
demand while also de-rating available supply. The scenario may additionally
specify a direct power disruption percentage.
"""
from django.conf import settings

from apps.common.utils import clamp, rounded


def calculate(
    heat_stress: float,
    total_substation_capacity: float,
    power_disruption_percentage: float,
    config: dict | None = None,
) -> dict:
    cfg = (config or settings.SIMULATION_CONFIG)["electricity"]
    base_demand = max(0.0, total_substation_capacity) * cfg["base_load_factor"]

    if base_demand <= 0:
        disruption = clamp(power_disruption_percentage)
        return {
            "score": rounded(disruption),
            "base_demand": 0.0,
            "estimated_demand": 0.0,
            "estimated_supply": 0.0,
            "demand_multiplier": 1.0,
            "method": "No substation capacity supplied; direct disruption used.",
        }

    demand_multiplier = 1.0 + (clamp(heat_stress) / 100.0) * cfg["heat_demand_weight"]
    estimated_demand = base_demand * demand_multiplier

    derating = 1.0 - (clamp(heat_stress) / 100.0) * cfg["heat_derating_weight"]
    available_fraction = (1.0 - clamp(power_disruption_percentage) / 100.0) * derating
    estimated_supply = base_demand * max(0.0, available_fraction)

    unmet = max(0.0, estimated_demand - estimated_supply)
    disruption = clamp((unmet / estimated_demand) * 100.0)

    return {
        "score": rounded(disruption),
        "base_demand": rounded(base_demand),
        "estimated_demand": rounded(estimated_demand),
        "estimated_supply": rounded(estimated_supply),
        "demand_multiplier": rounded(demand_multiplier, 3),
        "sector_disruption_percentage": rounded(clamp(power_disruption_percentage)),
        "method": "max(0, demand - supply) / demand * 100, clamped 0-100",
    }
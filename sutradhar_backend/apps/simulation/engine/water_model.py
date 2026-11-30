"""Water service availability model.

Effective Water Capacity = Base Capacity x Power Availability x Pump Availability.
Heat also increases household demand, which reduces effective availability.
"""
from django.conf import settings

from apps.common.utils import clamp, rounded


def calculate(
    electricity_disruption: float,
    water_reduction_percentage: float,
    total_pump_capacity: float,
    heat_stress: float = 0.0,
    config: dict | None = None,
) -> dict:
    cfg = (config or settings.SIMULATION_CONFIG)["water"]
    base_capacity = max(0.0, total_pump_capacity)

    power_availability = 1.0 - clamp(electricity_disruption) / 100.0
    pump_availability = 1.0 - clamp(water_reduction_percentage) / 100.0
    heat_demand_factor = 1.0 - (clamp(heat_stress) / 100.0) * cfg["heat_demand_weight"]

    availability_fraction = max(
        0.0, power_availability * pump_availability * heat_demand_factor
    )
    effective_capacity = base_capacity * availability_fraction
    disruption = clamp(100.0 - availability_fraction * 100.0)

    return {
        "score": rounded(disruption),
        "availability_score": rounded(availability_fraction * 100.0),
        "base_capacity": rounded(base_capacity),
        "effective_capacity": rounded(effective_capacity),
        "power_availability": rounded(power_availability, 3),
        "pump_availability": rounded(pump_availability, 3),
        "heat_demand_factor": rounded(heat_demand_factor, 3),
        "method": "100 - (power_availability * pump_availability * heat_demand_factor * 100)",
    }
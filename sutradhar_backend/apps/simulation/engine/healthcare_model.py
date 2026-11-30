"""Healthcare service pressure model.

Estimates service pressure rather than patient counts or mortality. Hospital
power availability combines grid availability with weighted generator backup.
"""
from django.conf import settings

from apps.common.utils import clamp, rounded


def backup_power_coverage(hospitals: list[dict]) -> float:
    """Capacity-weighted share of hospital capacity covered by backup power."""
    total_capacity = sum(max(0.0, h.get("capacity", 0)) for h in hospitals)
    if total_capacity <= 0:
        return 0.0
    covered = sum(
        max(0.0, h.get("capacity", 0)) * clamp(h.get("backup_capacity", 0)) / 100.0
        for h in hospitals
    )
    return (covered / total_capacity) * 100.0


def calculate(
    heat_stress: float,
    electricity_disruption: float,
    hospital_capacity_reduction_percentage: float,
    hospitals: list[dict],
    config: dict | None = None,
) -> dict:
    cfg = (config or settings.SIMULATION_CONFIG)["healthcare"]
    total_capacity = sum(max(0.0, h.get("capacity", 0)) for h in hospitals)

    power_availability = 1.0 - clamp(electricity_disruption) / 100.0
    backup_coverage = backup_power_coverage(hospitals) / 100.0
    effective_power = min(1.0, power_availability + backup_coverage * (1.0 - power_availability))

    operational_factor = 1.0 - clamp(hospital_capacity_reduction_percentage) / 100.0
    capacity_factor = max(0.05, operational_factor * effective_power)

    demand_multiplier = 1.0 + (clamp(heat_stress) / 100.0) * cfg["heat_demand_weight"]
    ratio = demand_multiplier / capacity_factor
    pressure = clamp((ratio - 1.0) * cfg["pressure_scale"])

    return {
        "score": rounded(pressure),
        "total_capacity": rounded(total_capacity),
        "effective_capacity": rounded(total_capacity * capacity_factor),
        "power_availability": rounded(power_availability, 3),
        "backup_coverage_percentage": rounded(backup_coverage * 100.0),
        "effective_power_availability": rounded(effective_power, 3),
        "demand_multiplier": rounded(demand_multiplier, 3),
        "capacity_factor": rounded(capacity_factor, 3),
        "method": "clamp(((heat demand multiplier / capacity factor) - 1) * scale)",
    }
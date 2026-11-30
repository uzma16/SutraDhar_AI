"""Rule-based heat stress model.

The thresholds below are prototype assumptions, not official medical or
meteorological standards. They are configurable through SIMULATION_CONFIG.
"""
from django.conf import settings

from apps.common.utils import clamp, rounded


def temperature_impact(temperature: float, config: dict | None = None) -> float:
    cfg = (config or settings.SIMULATION_CONFIG)["heat"]
    baseline = cfg["baseline_temp"]      # 35°C
    elevated = cfg["elevated_temp"]      # 40°C
    extreme = cfg["extreme_temp"]        # 45°C

    if temperature < baseline:
        # Baseline conditions scale gently below 35°C.
        return clamp((temperature - 20.0) / (baseline - 20.0) * 20.0, 0.0, 20.0)
    if temperature < elevated:
        return 20.0 + (temperature - baseline) / (elevated - baseline) * 22.0
    if temperature < extreme:
        return 42.0 + (temperature - elevated) / (extreme - elevated) * 20.0
    # Extreme heat curve; still bounded so heat stress is not permanently saturated.
    return 62.0 + min(1.0, (temperature - extreme) / 10.0) * 25.0


def duration_factor(duration_days: int, config: dict | None = None) -> float:
    cfg = (config or settings.SIMULATION_CONFIG)["heat"]
    factor = 1.0 + cfg["duration_factor_step"] * (max(1, duration_days) - 1)
    return min(cfg["duration_factor_cap"], factor)


def vulnerability_factor(vulnerability_score: float, config: dict | None = None) -> float:
    cfg = (config or settings.SIMULATION_CONFIG)["heat"]
    score = clamp(vulnerability_score, 0.0, 100.0)
    return cfg["vulnerability_base"] + (score / 100.0) * cfg["vulnerability_weight"]


def heat_category(temperature: float, config: dict | None = None) -> str:
    cfg = (config or settings.SIMULATION_CONFIG)["heat"]
    if temperature < cfg["baseline_temp"]:
        return "BASELINE"
    if temperature < cfg["elevated_temp"]:
        return "ELEVATED"
    if temperature < cfg["extreme_temp"]:
        return "HIGH"
    return "EXTREME"


def calculate(
    temperature: float,
    duration_days: int,
    vulnerability_score: float,
    config: dict | None = None,
) -> dict:
    """Heat Stress Score = Temperature Impact x Duration Factor x Vulnerability Factor."""
    t_impact = temperature_impact(temperature, config)
    d_factor = duration_factor(duration_days, config)
    v_factor = vulnerability_factor(vulnerability_score, config)
    score = clamp(t_impact * d_factor * v_factor)
    return {
        "score": rounded(score),
        "temperature_impact": rounded(t_impact),
        "duration_factor": rounded(d_factor, 3),
        "vulnerability_factor": rounded(v_factor, 3),
        "category": heat_category(temperature, config),
        "method": "temperature_impact * duration_factor * vulnerability_factor, clamped 0-100",
    }
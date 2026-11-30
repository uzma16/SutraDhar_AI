"""Transforms raw simulation outputs into ward-level and summary insights."""
from django.conf import settings

from apps.common.utils import clamp, percentage, risk_classification, rounded

from . import heat_model
from .dependency_graph import simulated_status

SECTOR_FIELDS = ("heat", "electricity", "water", "healthcare")


def _average(values: list[float], fallback: float) -> float:
    return sum(values) / len(values) if values else fallback


def _ward_sector_scores(
    ward: dict,
    sector_scores: dict,
    node_scores: dict,
    infrastructure_by_ward: dict,
) -> dict:
    assets = infrastructure_by_ward.get(ward["id"], [])
    power_scores = [
        node_scores.get(a["id"], 0.0)
        for a in assets
        if a["type"] == "POWER_SUBSTATION"
    ]
    water_scores = [
        node_scores.get(a["id"], 0.0) for a in assets if a["type"] == "WATER_PUMP"
    ]
    health_scores = [
        node_scores.get(a["id"], 0.0) for a in assets if a["type"] == "HOSPITAL"
    ]
    return {
        "heat": sector_scores["heat"],
        "electricity": _average(power_scores, sector_scores["electricity"]),
        "water": _average(water_scores, sector_scores["water"]),
        "healthcare": _average(health_scores, sector_scores["healthcare"]),
    }


def _intervention_relief(ward_id: int, interventions: list[dict], effects: dict) -> dict:
    relief = {"heat": 0.0, "electricity": 0.0, "water": 0.0, "healthcare": 0.0}
    for item in interventions:
        if item["ward_id"] != ward_id:
            continue
        quantity = item.get("quantity", 0)
        if item["type"] == "WATER_TANKER":
            effect = effects["WATER_TANKER"]
            relief["water"] += effect["water"] * quantity
        elif item["type"] == "BACKUP_GENERATOR":
            effect = effects["BACKUP_GENERATOR"]
            relief["electricity"] += effect["electricity"] * quantity
            relief["healthcare"] += effect["healthcare"] * quantity
        elif item["type"] == "COOLING_CENTRE_SLOTS":
            effect = effects["COOLING_CENTRE_SLOTS"]
            relief["heat"] += effect["heat"] * quantity
    return relief


def calculate_ward_impacts(
    wards: list[dict],
    infrastructure: list[dict],
    node_scores: dict,
    sector_scores: dict,
    temperature: float,
    duration_days: int,
    interventions: list[dict] | None = None,
    config: dict | None = None,
    effects: dict | None = None,
) -> list[dict]:
    cfg = config or settings.SIMULATION_CONFIG
    effect_cfg = effects or settings.INTERVENTION_EFFECTS
    ward_weights = cfg["ward_weights"]
    interventions = interventions or []

    infrastructure_by_ward: dict[int, list[dict]] = {}
    for asset in infrastructure:
        infrastructure_by_ward.setdefault(asset["ward_id"], []).append(asset)

    results = []
    for ward in wards:
        heat = heat_model.calculate(
            temperature,
            duration_days,
            ward["vulnerability_score"],
            cfg,
        )["score"]
        base = _ward_sector_scores(ward, sector_scores, node_scores, infrastructure_by_ward)

        cooling_relief = clamp(ward.get("cooling_access_percentage", 0.0)) * 0.08
        relief = _intervention_relief(ward["id"], interventions, effect_cfg)

        heat_after = clamp(heat - cooling_relief - relief["heat"])
        electricity_after = clamp(base["electricity"] - relief["electricity"])
        water_after = clamp(base["water"] - relief["water"])
        healthcare_after = clamp(base["healthcare"] - relief["healthcare"])

        overall = (
            heat_after * ward_weights["heat"]
            + electricity_after * ward_weights["electricity"]
            + water_after * ward_weights["water"]
            + healthcare_after * ward_weights["healthcare"]
        )
        # Vulnerability increases the human impact of the same modelled service disruption.
        overall = clamp(overall * (0.85 + clamp(ward["vulnerability_score"]) / 300.0))

        population = ward.get("population", 0)
        elderly = clamp(ward.get("elderly_population_percentage", 0.0)) / 100.0
        outdoor = clamp(ward.get("outdoor_worker_percentage", 0.0)) / 100.0
        sensitive_share = min(1.0, elderly + outdoor)
        exposed_raw = population * overall / 100.0
        exposed = int(round(exposed_raw / 100.0) * 100)
        vulnerable_exposed = int(
            round(population * sensitive_share * overall / 100.0 / 100.0) * 100
        )

        drivers = sorted(
            [
                ("heat", heat_after),
                ("electricity", electricity_after),
                ("water", water_after),
                ("healthcare", healthcare_after),
            ],
            key=lambda item: item[1],
            reverse=True,
        )
        results.append(
            {
                "ward_id": ward["id"],
                "ward_code": ward.get("ward_code"),
                "ward_name": ward["name"],
                "population": population,
                "vulnerability_score": rounded(ward["vulnerability_score"]),
                "heat_stress": rounded(heat_after),
                "electricity_disruption": rounded(electricity_after),
                "water_disruption": rounded(water_after),
                "healthcare_pressure": rounded(healthcare_after),
                "impact_score": rounded(overall),
                "risk_classification": risk_classification(overall),
                "exposed_population": exposed,
                "vulnerable_population_exposed": vulnerable_exposed,
                "primary_drivers": [driver for driver, _ in drivers[:2]],
                "interventions_applied": [
                    item
                    for item in interventions
                    if item["ward_id"] == ward["id"]
                ],
            }
        )
    return results


def build_impact_summary(
    scenario_id: int | None,
    ward_impacts: list[dict],
    sector_scores: dict,
    overall_severity: float,
    critical_infrastructure: list[dict],
) -> dict:
    high_risk = [w for w in ward_impacts if w["impact_score"] > 50]
    critical = [w for w in ward_impacts if w["impact_score"] > 75]
    distribution = {"LOW": 0, "MODERATE": 0, "HIGH": 0, "CRITICAL": 0}
    for ward in ward_impacts:
        distribution[ward["risk_classification"]] += 1

    return {
        "scenario_id": scenario_id,
        "overall_crisis_severity": rounded(overall_severity),
        "risk_classification": risk_classification(overall_severity),
        "affected_infrastructure_count": len(critical_infrastructure),
        "high_risk_wards_count": len(high_risk),
        "critical_wards_count": len(critical),
        "population_exposure": sum(w["exposed_population"] for w in ward_impacts),
        "vulnerable_population_exposure": sum(
            w["vulnerable_population_exposed"] for w in ward_impacts
        ),
        "electricity_service_disruption": rounded(sector_scores["electricity"]),
        "water_service_disruption": rounded(sector_scores["water"]),
        "healthcare_service_pressure": rounded(sector_scores["healthcare"]),
        "heat_stress": rounded(sector_scores["heat"]),
        "ward_risk_distribution": distribution,
        "critical_infrastructure": critical_infrastructure,
        "high_risk_wards": [
            {
                "ward_id": ward["ward_id"],
                "ward_code": ward["ward_code"],
                "ward_name": ward["ward_name"],
                "impact_score": ward["impact_score"],
                "risk_classification": ward["risk_classification"],
            }
            for ward in sorted(
                ward_impacts, key=lambda item: item["impact_score"], reverse=True
            )
            if ward["impact_score"] > 50
        ],
        "note": (
            "Population exposure is a modelled estimate derived from illustrative ward "
            "population and impact scores, rounded to the nearest 100. It is not an "
            "observed count."
        ),
    }


def critical_infrastructure(
    infrastructure: list[dict], node_scores: dict, threshold: float = 55.0
) -> list[dict]:
    assets = []
    for asset in infrastructure:
        score = node_scores.get(asset["id"], 0.0)
        if score < threshold:
            continue
        simulated = simulated_status(score)
        assets.append(
            {
                "id": asset["id"],
                "name": asset["name"],
                "infrastructure_type": asset["type"],
                "ward_id": asset["ward_id"],
                "ward_code": asset.get("ward_code"),
                "criticality_score": rounded(asset.get("criticality_score", 0)),
                "disruption_score": rounded(score),
                "current_status": asset.get("current_status", "OPERATIONAL"),
                "simulated_status": simulated,
                "priority": "CRITICAL" if score >= 75 else "HIGH",
                "requires_intervention": True,
            }
        )
    assets.sort(key=lambda item: item["disruption_score"] * item["criticality_score"], reverse=True)
    return assets


def status_changes(infrastructure: list[dict], node_scores: dict) -> list[dict]:
    changes = []
    for asset in infrastructure:
        current = asset.get("current_status", "OPERATIONAL")
        simulated = simulated_status(node_scores.get(asset["id"], 0.0))
        if simulated != current:
            changes.append(
                {
                    "id": asset["id"],
                    "name": asset["name"],
                    "infrastructure_type": asset["type"],
                    "ward_code": asset.get("ward_code"),
                    "from_status": current,
                    "to_status": simulated,
                    "disruption_score": rounded(node_scores.get(asset["id"], 0.0)),
                }
            )
    return changes


def weighted_relief(
    before_wards: list[dict],
    after_wards: list[dict],
    wards_by_id: dict[int, dict],
) -> dict:
    """Population-weighted citywide reduction for each sector from interventions."""
    total_population = sum(max(0, w.get("population", 0)) for w in wards_by_id.values()) or 1
    relief = {"heat": 0.0, "electricity": 0.0, "water": 0.0, "healthcare": 0.0}
    for before, after in zip(before_wards, after_wards):
        weight = max(0, wards_by_id[before["ward_id"]].get("population", 0)) / total_population
        for sector, field in (
            ("heat", "heat_stress"),
            ("electricity", "electricity_disruption"),
            ("water", "water_disruption"),
            ("healthcare", "healthcare_pressure"),
        ):
            relief[sector] += max(0.0, before[field] - after[field]) * weight
    return {key: rounded(value) for key, value in relief.items()}


def sector_percentages(sector_scores: dict) -> dict:
    return {
        "electricity": rounded(100.0 - sector_scores["electricity"]),
        "water": rounded(100.0 - sector_scores["water"]),
        "healthcare": rounded(100.0 - sector_scores["healthcare"]),
        "heat": rounded(sector_scores["heat"]),
    }
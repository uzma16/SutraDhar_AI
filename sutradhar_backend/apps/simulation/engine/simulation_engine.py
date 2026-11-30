"""Deterministic cascading crisis simulation engine.

The engine never calls external AI services. It receives plain data
structures, computes a fully traceable result, and returns it for persistence.
"""
from collections import defaultdict
from datetime import datetime, timezone as dt_timezone

from django.conf import settings

from apps.common.utils import clamp, rounded

from . import dependency_graph, electricity_model, healthcare_model, heat_model, impact_analysis
from . import water_model


def _average(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _population_weighted_vulnerability(wards: list[dict]) -> float:
    total_population = sum(max(0, w.get("population", 0)) for w in wards)
    if total_population <= 0:
        return _average([w.get("vulnerability_score", 0.0) for w in wards])
    weighted = sum(
        max(0, w.get("population", 0)) * clamp(w.get("vulnerability_score", 0.0))
        for w in wards
    )
    return weighted / total_population


def _apply_node_intervention_relief(
    infrastructure: list[dict],
    node_scores: dict[int, float],
    interventions: list[dict],
    effects: dict,
) -> dict[int, float]:
    """Reduce asset-level modelled stress for wards receiving interventions.

    This is a transparent modelling assumption: generators relieve substations
    and hospitals, tankers ease pressure on pumping assets, and cooling slot
    deployments act on population heat exposure rather than assets.
    """
    by_ward: dict[int, list[dict]] = defaultdict(list)
    for item in interventions:
        by_ward[item["ward_id"]].append(item)

    adjusted = dict(node_scores)
    for asset in infrastructure:
        relief = 0.0
        for item in by_ward.get(asset["ward_id"], []):
            quantity = item.get("quantity", 0)
            if item["type"] == "BACKUP_GENERATOR":
                if asset["type"] == "POWER_SUBSTATION":
                    relief += 10.0 * quantity
                elif asset["type"] == "HOSPITAL":
                    relief += 6.0 * quantity
            elif item["type"] == "WATER_TANKER" and asset["type"] == "WATER_PUMP":
                relief += 5.0 * quantity
        adjusted[asset["id"]] = clamp(node_scores.get(asset["id"], 0.0) - relief)
    return adjusted


def _intervention_summary(interventions: list[dict], relief: dict) -> dict:
    totals: dict[str, int] = defaultdict(int)
    for item in interventions:
        totals[item["type"]] += item.get("quantity", 0)
    return {
        "count": len(interventions),
        "quantities": dict(totals),
        "modelled_citywide_relief": relief,
    }


def build_simulation(
    city: dict,
    wards: list[dict],
    infrastructure: list[dict],
    dependencies: list[dict],
    scenario: dict,
    interventions: list[dict] | None = None,
    config: dict | None = None,
    effects: dict | None = None,
    scenario_id: int | None = None,
) -> dict:
    cfg = config or settings.SIMULATION_CONFIG
    effect_cfg = effects or settings.INTERVENTION_EFFECTS
    interventions = interventions or []

    temperature = float(scenario["temperature"])
    duration = int(scenario["duration_days"])

    # --- A. Heat stress (city and per ward) ---------------------------------
    city_vulnerability = _population_weighted_vulnerability(wards)
    city_heat = heat_model.calculate(temperature, duration, city_vulnerability, cfg)

    # --- B. Electricity ------------------------------------------------------
    substations = [a for a in infrastructure if a["type"] == "POWER_SUBSTATION"]
    total_power_capacity = sum(max(0.0, a.get("capacity", 0)) for a in substations)
    electricity = electricity_model.calculate(
        city_heat["score"],
        total_power_capacity,
        scenario.get("power_disruption_percentage", 0.0),
        cfg,
    )

    # --- C. Water ------------------------------------------------------------
    pumps = [a for a in infrastructure if a["type"] == "WATER_PUMP"]
    total_pump_capacity = sum(max(0.0, a.get("capacity", 0)) for a in pumps)
    water = water_model.calculate(
        electricity["score"],
        scenario.get("water_reduction_percentage", 0.0),
        total_pump_capacity,
        city_heat["score"],
        cfg,
    )

    # --- D. Healthcare -------------------------------------------------------
    hospitals = [a for a in infrastructure if a["type"] == "HOSPITAL"]
    healthcare = healthcare_model.calculate(
        city_heat["score"],
        electricity["score"],
        scenario.get("hospital_capacity_reduction_percentage", 0.0),
        hospitals,
        cfg,
    )

    base_sectors = {
        "heat": city_heat["score"],
        "electricity": electricity["score"],
        "water": water["score"],
        "healthcare": healthcare["score"],
    }

    # --- F. Cascading propagation over NetworkX graph ------------------------
    graph = dependency_graph.build_graph(infrastructure, dependencies)
    initial_scores = dependency_graph.initial_disruption(infrastructure, base_sectors)
    propagation = dependency_graph.propagate(graph, initial_scores, cfg)
    node_scores = _apply_node_intervention_relief(
        infrastructure, propagation["scores"], interventions, effect_cfg
    )

    wards_by_id = {ward["id"]: ward for ward in wards}
    before_wards = impact_analysis.calculate_ward_impacts(
        wards,
        infrastructure,
        node_scores,
        base_sectors,
        temperature,
        duration,
        interventions=[],
        config=cfg,
        effects=effect_cfg,
    )
    ward_impacts = impact_analysis.calculate_ward_impacts(
        wards,
        infrastructure,
        node_scores,
        base_sectors,
        temperature,
        duration,
        interventions=interventions,
        config=cfg,
        effects=effect_cfg,
    )

    # Citywide service relief is the population-weighted ward-level reduction.
    relief = impact_analysis.weighted_relief(before_wards, ward_impacts, wards_by_id)
    final_sectors = {
        sector: rounded(clamp(base_sectors[sector] - relief[sector]))
        for sector in ("heat", "electricity", "water", "healthcare")
    }

    severity_weights = cfg["severity_weights"]
    overall_severity = rounded(
        clamp(
            final_sectors["heat"] * severity_weights["heat"]
            + final_sectors["electricity"] * severity_weights["electricity"]
            + final_sectors["water"] * severity_weights["water"]
            + final_sectors["healthcare"] * severity_weights["healthcare"]
        )
    )

    population_exposure = sum(w["exposed_population"] for w in ward_impacts)
    vulnerable_exposure = sum(w["vulnerable_population_exposed"] for w in ward_impacts)

    critical_assets = impact_analysis.critical_infrastructure(
        infrastructure, node_scores
    )
    changes = impact_analysis.status_changes(infrastructure, node_scores)
    pathways = dependency_graph.extract_pathways(graph, node_scores)
    impact_summary = impact_analysis.build_impact_summary(
        scenario_id=scenario_id,
        ward_impacts=ward_impacts,
        sector_scores=final_sectors,
        overall_severity=overall_severity,
        critical_infrastructure=critical_assets,
    )

    names = {asset["id"]: asset["name"] for asset in infrastructure}
    top_edges = [
        {
            **edge,
            "source_name": names.get(edge["source"]),
            "target_name": names.get(edge["target"]),
        }
        for edge in propagation["edge_contributions"][:8]
        if edge["contribution"] > 0
    ]

    assumptions = [
        "All city, ward and infrastructure records are synthetic demonstration data.",
        "Heat thresholds (35/40/45°C) are configurable prototype assumptions, not official meteorological or medical standards.",
        "Heat Stress Score = temperature impact × duration factor × vulnerability factor, clamped to 0-100.",
        "Electricity demand increases with heat while supply is de-rated; unmet demand becomes the disruption score.",
        "Water availability multiplies grid availability, pump availability and a heat demand factor.",
        "Healthcare pressure combines grid power, weighted generator backup, operational capacity and heat demand.",
        "Cascading propagation uses a damped noisy-OR rule with max aggregation, bounded 0-100, with iteration and convergence limits.",
        "Population exposure is modelled as ward population × impact score, not an observed count.",
        "Intervention relief uses fixed illustrative effectiveness assumptions for tankers, generators and cooling slots.",
        "The model does not estimate diagnoses, mortality or official warnings.",
    ]

    return {
        "city": {
            "id": city["id"],
            "name": city["name"],
            "population": city.get("population", 0),
            "average_vulnerability": rounded(city_vulnerability),
            "is_synthetic": city.get("is_synthetic", True),
        },
        "scenario": {
            "temperature": temperature,
            "duration_days": duration,
            "heat_severity": scenario.get("heat_severity"),
            "power_disruption_percentage": scenario.get("power_disruption_percentage", 0),
            "water_reduction_percentage": scenario.get("water_reduction_percentage", 0),
            "hospital_capacity_reduction_percentage": scenario.get(
                "hospital_capacity_reduction_percentage", 0
            ),
        },
        "overall_severity": overall_severity,
        "risk_classification": impact_summary["risk_classification"],
        "heat_stress": final_sectors["heat"],
        "sector_impacts": {
            "electricity": final_sectors["electricity"],
            "water": final_sectors["water"],
            "healthcare": final_sectors["healthcare"],
            "heat": final_sectors["heat"],
        },
        "service_availability": impact_analysis.sector_percentages(final_sectors),
        "sector_details": {
            "heat": {**city_heat, "temperature_c": temperature, "duration_days": duration},
            "electricity": electricity,
            "water": water,
            "healthcare": healthcare,
            "base_sector_scores": base_sectors,
            "final_sector_scores": final_sectors,
        },
        "population_exposure": population_exposure,
        "vulnerable_population_exposure": vulnerable_exposure,
        "ward_impacts": ward_impacts,
        "impact_summary": impact_summary,
        "affected_infrastructure": critical_assets,
        "infrastructure_status_changes": changes,
        "cascading_pathways": pathways,
        "dependency_graph": dependency_graph.graph_payload(graph, node_scores),
        "propagation": {
            "iterations": propagation["iterations"],
            "converged": propagation["converged"],
            "max_iterations": propagation["max_iterations"],
            "aggregation": propagation["aggregation"],
            "top_edges": top_edges,
        },
        "interventions_applied": [
            {
                "ward_id": item["ward_id"],
                "intervention_type": item["type"],
                "quantity": item.get("quantity", 0),
            }
            for item in interventions
        ],
        "intervention_summary": _intervention_summary(interventions, relief),
        "assumptions": assumptions,
        "synthetic_data": True,
        "model_version": "1.0-demo",
        "generated_at": datetime.now(dt_timezone.utc).isoformat(),
    }
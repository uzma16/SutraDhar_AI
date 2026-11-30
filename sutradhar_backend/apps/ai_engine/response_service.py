import logging

from apps.common.exceptions import ApiError
from apps.common.utils import rounded
from apps.scenarios.models import Intervention
from apps.optimisation.serializers import InterventionSerializer

from .gemini_client import GeminiClient, GeminiError, extract_json
from .models import AIReport
from .prompts import build_prompt

logger = logging.getLogger("sutradhar")

STRING_LISTS = [
    "critical_findings",
    "cascading_impacts",
    "recommendations",
    "priority_wards",
    "resource_tradeoffs",
    "assumptions",
    "uncertainties",
]
MAX_ITEMS = 8
MAX_TEXT = 600


class AIResponseValidationError(ValueError):
    pass


def _normalise_item(item):
    if isinstance(item, str):
        return item.strip()[:MAX_TEXT]
    if isinstance(item, dict):
        cleaned = {}
        for key, value in item.items():
            if isinstance(value, (str, int, float, bool)) or value is None:
                cleaned[str(key)] = (
                    value[:MAX_TEXT] if isinstance(value, str) else value
                )
        return cleaned
    if isinstance(item, (int, float, bool)):
        return str(item)
    raise AIResponseValidationError("List items must be strings or simple objects.")


def validate_ai_payload(data: dict) -> dict:
    """Validate and normalise Gemini output before the API returns it."""
    if not isinstance(data, dict):
        raise AIResponseValidationError("AI response must be a JSON object.")

    summary = data.get("executive_summary")
    if not isinstance(summary, str) or not summary.strip():
        raise AIResponseValidationError("executive_summary must be a non-empty string.")

    normalised = {"executive_summary": summary.strip()[:MAX_TEXT]}
    for key in STRING_LISTS:
        value = data.get(key, [])
        if value is None:
            value = []
        if not isinstance(value, list):
            raise AIResponseValidationError(f"{key} must be an array.")
        normalised[key] = [_normalise_item(item) for item in value][:MAX_ITEMS]
    return normalised


def _top_wards(result, limit=5) -> list[dict]:
    wards = sorted(
        result.results.get("ward_impacts", []),
        key=lambda item: item["impact_score"],
        reverse=True,
    )
    return [
        {
            "ward_code": ward["ward_code"],
            "ward_name": ward["ward_name"],
            "impact_score": ward["impact_score"],
            "risk_classification": ward["risk_classification"],
            "heat_stress": ward["heat_stress"],
            "water_disruption": ward["water_disruption"],
            "electricity_disruption": ward["electricity_disruption"],
            "healthcare_pressure": ward["healthcare_pressure"],
            "exposed_population": ward["exposed_population"],
        }
        for ward in wards[:limit]
    ]


def build_context(scenario, result) -> dict:
    payload = result.results
    interventions = scenario.interventions.select_related("ward")
    return {
        "city": payload.get("city"),
        "scenario": payload.get("scenario"),
        "overall_severity": payload.get("overall_severity"),
        "risk_classification": payload.get("risk_classification"),
        "sector_impacts": payload.get("sector_impacts"),
        "service_availability": payload.get("service_availability"),
        "population_exposure": payload.get("population_exposure"),
        "vulnerable_population_exposure": payload.get("vulnerable_population_exposure"),
        "top_wards": _top_wards(result),
        "critical_infrastructure": payload.get("affected_infrastructure", [])[:5],
        "cascading_pathways": payload.get("cascading_pathways", [])[:5],
        "planned_interventions": InterventionSerializer(interventions, many=True).data,
        "resource_limits": payload.get("intervention_summary"),
        "simulation_assumptions": payload.get("assumptions", [])[:6],
        "data_classification": "ALL INPUTS AND OUTPUTS ARE SYNTHETIC DEMONSTRATION DATA",
    }


def fallback_payload(scenario, result) -> dict:
    payload = result.results
    summary = payload.get("impact_summary", {})
    sectors = payload.get("sector_impacts", {})
    wards = sorted(
        payload.get("ward_impacts", []),
        key=lambda item: item["impact_score"],
        reverse=True,
    )
    pathways = payload.get("cascading_pathways", [])[:3]
    interventions = scenario.interventions.select_related("ward")

    critical_findings = [
        f"Overall modelled crisis severity is {payload.get('overall_severity', 0)}/100 "
        f"({payload.get('risk_classification', 'UNKNOWN')}) under the scenario assumptions.",
        f"Sector pressure: electricity {sectors.get('electricity', 0)}/100, "
        f"water {sectors.get('water', 0)}/100, healthcare {sectors.get('healthcare', 0)}/100.",
    ]
    if wards:
        worst = wards[0]
        critical_findings.append(
            f"{worst['ward_code']} {worst['ward_name']} has the highest ward impact "
            f"({worst['impact_score']}/100, {worst['risk_classification']}), with "
            f"{worst['exposed_population']:,} residents in the modelled exposure estimate."
        )
    if summary.get("affected_infrastructure_count"):
        critical_findings.append(
            f"{summary['affected_infrastructure_count']} infrastructure assets exceed the "
            "modelled critical-disruption threshold."
        )

    cascading = [
        f"{pathway['description']} (pathway score {pathway['pathway_score']})"
        for pathway in pathways
    ]
    if not cascading:
        cascading.append(
            "No high-scoring dependency pathway was identified in the modelled graph."
        )

    recommendations = [
        intervention.recommendation for intervention in interventions
    ]
    if not recommendations:
        recommendations = [
            "Run the resource optimisation endpoint to generate a feasible allocation "
            "from the available water tankers, backup generators and cooling slots.",
            "Prioritise the highest-impact wards for monitoring and welfare outreach under "
            "the modelled scenario.",
        ]

    priority_wards = [
        {
            "ward_code": ward["ward_code"],
            "ward_name": ward["ward_name"],
            "priority": ward["risk_classification"],
            "reason": (
                f"Impact score {ward['impact_score']}/100 with modelled heat stress "
                f"{ward['heat_stress']}/100 and water disruption {ward['water_disruption']}/100."
            ),
        }
        for ward in wards[:3]
    ]

    tradeoffs = []
    for intervention in interventions:
        tradeoffs.append(
            f"{intervention.get_intervention_type_display()} ({intervention.resource_quantity} "
            f"{'slots' if intervention.intervention_type == Intervention.Type.COOLING_CENTRE_SLOTS else 'unit(s)'}) "
            f"allocated to {intervention.ward.ward_code}; expected modelled impact reduction "
            f"{intervention.expected_modelled_impact_reduction:.1f} points."
        )
    if not tradeoffs:
        tradeoffs.append(
            "No allocation has been generated; resource trade-offs cannot be compared yet."
        )

    assumptions = payload.get("assumptions", [])[:5]
    uncertainties = [
        "All city, infrastructure and population records are synthetic demonstration data.",
        "Thresholds and intervention effectiveness values are prototype assumptions, not validated operational standards.",
        "Population exposure is a modelled estimate and not an observed or forecast count of affected people.",
        "This output is decision support only and must not be treated as an official emergency warning.",
    ]

    return validate_ai_payload(
        {
            "executive_summary": (
                f"The deterministic simulation indicates {payload.get('risk_classification', 'an elevated')} "
                f"modelled crisis severity of {payload.get('overall_severity', 0)}/100 for "
                f"{scenario.city.name}. Cascading effects are modelled from synthetic infrastructure "
                "dependencies; values are illustrative and not official predictions."
            ),
            "critical_findings": critical_findings,
            "cascading_impacts": cascading,
            "recommendations": recommendations,
            "priority_wards": priority_wards,
            "resource_tradeoffs": tradeoffs,
            "assumptions": assumptions,
            "uncertainties": uncertainties,
        }
    )


def generate_ai_response(scenario, client: GeminiClient | None = None):
    result = scenario.latest_result
    if result is None:
        raise ApiError(
            "Run the simulation before generating an AI response.",
            code="simulation_required",
            status_code=409,
        )

    client = client or GeminiClient()
    payload = None
    source = AIReport.Source.FALLBACK
    model_name = ""
    error_message = ""

    if client.is_configured:
        try:
            raw = client.generate_json(build_prompt(build_context(scenario, result)))
            payload = validate_ai_payload(extract_json(raw))
            source = AIReport.Source.GEMINI
            model_name = client.model
        except (GeminiError, AIResponseValidationError) as exc:
            error_message = str(exc)
            logger.warning("Gemini response rejected, using fallback: %s", exc)
        except Exception as exc:  # noqa: BLE001 - never break the dashboard
            error_message = str(exc)
            logger.exception("Unexpected AI service failure, using fallback")

    if payload is None:
        payload = fallback_payload(scenario, result)

    report = AIReport.objects.create(
        scenario=scenario,
        source=source,
        model_name=model_name,
        payload=payload,
        error=error_message,
    )
    return report


def latest_ai_report(scenario):
    report = scenario.ai_reports.order_by("-created_at").first()
    if report is None:
        raise ApiError(
            "No AI response exists for this scenario. Generate one first.",
            code="ai_response_not_found",
            status_code=404,
        )
    return report
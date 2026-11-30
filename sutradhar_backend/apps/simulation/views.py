from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.exceptions import ApiError
from apps.common.permissions import IsEditorOrReadOnly
from apps.common.utils import rounded
from apps.scenarios.models import Scenario

from .services import execute_scenario


def get_scenario(pk) -> Scenario:
    return get_object_or_404(
        Scenario.objects.select_related("city").prefetch_related(
            "city__wards", "city__infrastructure__ward", "interventions"
        ),
        pk=pk,
    )


def get_latest_result(scenario: Scenario):
    result = scenario.latest_result
    if result is None:
        raise ApiError(
            "No simulation result exists for this scenario. Run the simulation first.",
            code="result_not_found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return result


class RunSimulationView(APIView):
    permission_classes = [IsAuthenticated, IsEditorOrReadOnly]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "simulation"

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, pk):
        scenario = get_scenario(pk)
        result = execute_scenario(scenario)
        payload = result.results
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "simulation_status": result.simulation_status,
                "result_id": result.id,
                "overall_severity": rounded(result.overall_severity),
                "heat_stress": rounded(result.heat_stress),
                "risk_classification": payload["risk_classification"],
                "sector_impacts": payload["sector_impacts"],
                "service_availability": payload["service_availability"],
                "high_risk_wards": payload["impact_summary"]["high_risk_wards"],
                "affected_infrastructure": payload["affected_infrastructure"],
                "population_exposure": result.population_exposure,
                "vulnerable_population_exposure": result.vulnerable_population_exposure,
                "cascading_pathways": payload["cascading_pathways"],
                "assumptions": payload["assumptions"],
                "interventions_applied": payload["interventions_applied"],
                "synthetic_data": True,
            }
        )


class SimulationResultView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk):
        scenario = get_scenario(pk)
        result = get_latest_result(scenario)
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "result_id": result.id,
                "simulation_status": result.simulation_status,
                "created_at": result.created_at,
                "overall_severity": rounded(result.overall_severity),
                "sector_impacts": result.results.get("sector_impacts", {}),
                "population_exposure": result.population_exposure,
                "assumptions": result.assumptions,
                "results": result.results,
            }
        )


class ImpactAnalysisView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk):
        scenario = get_scenario(pk)
        result = get_latest_result(scenario)
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "impact_analysis": result.results.get("impact_summary", {}),
            }
        )


class WardImpactsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk):
        scenario = get_scenario(pk)
        result = get_latest_result(scenario)
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "count": len(result.results.get("ward_impacts", [])),
                "ward_impacts": result.results.get("ward_impacts", []),
            }
        )


class CascadingPathwaysView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk):
        scenario = get_scenario(pk)
        result = get_latest_result(scenario)
        payload = result.results
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "cascading_pathways": payload.get("cascading_pathways", []),
                "propagation": payload.get("propagation", {}),
                "dependency_graph": payload.get("dependency_graph", {}),
            }
        )
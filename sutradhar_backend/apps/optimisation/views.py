from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.permissions import IsEditorOrReadOnly
from apps.scenarios.models import Intervention, Scenario

from .serializers import InterventionSerializer
from .services import optimise_scenario_resources


class OptimiseResourcesView(APIView):
    permission_classes = [IsAuthenticated, IsEditorOrReadOnly]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "simulation"

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, pk):
        scenario = get_object_or_404(Scenario, pk=pk)
        outcome = optimise_scenario_resources(scenario)
        rows = Intervention.objects.filter(scenario=scenario).select_related("ward")
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "message": "Resource allocation generated.",
                "interventions": InterventionSerializer(rows, many=True).data,
                **{
                    key: outcome[key]
                    for key in (
                        "allocations",
                        "inventory_before",
                        "inventory_after",
                        "allocated_totals",
                        "method",
                        "note",
                    )
                },
            }
        )


class InterventionsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk):
        scenario = get_object_or_404(Scenario, pk=pk)
        rows = Intervention.objects.filter(scenario=scenario).select_related("ward")
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "count": rows.count(),
                "interventions": InterventionSerializer(rows, many=True).data,
                "note": "Interventions are illustrative modelled recommendations, not official instructions.",
            }
        )
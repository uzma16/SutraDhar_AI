from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.scenarios.models import Scenario

from .services import compare_scenarios


class CompareRequestSerializer(serializers.Serializer):
    baseline_scenario_id = serializers.IntegerField()
    intervention_scenario_id = serializers.IntegerField()


class ScenarioComparisonView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "simulation"

    @extend_schema(request=CompareRequestSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = CompareRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        baseline = get_object_or_404(
            Scenario, pk=serializer.validated_data["baseline_scenario_id"]
        )
        intervention = get_object_or_404(
            Scenario, pk=serializer.validated_data["intervention_scenario_id"]
        )
        comparison = compare_scenarios(baseline, intervention)
        return Response({"success": True, "comparison": comparison})
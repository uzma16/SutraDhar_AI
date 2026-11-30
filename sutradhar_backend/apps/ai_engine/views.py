from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.permissions import IsEditorOrReadOnly
from apps.scenarios.models import Scenario

from .response_service import generate_ai_response, latest_ai_report


class GenerateAIResponseView(APIView):
    permission_classes = [IsAuthenticated, IsEditorOrReadOnly]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, pk):
        scenario = get_object_or_404(Scenario, pk=pk)
        report = generate_ai_response(scenario)
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "report_id": report.id,
                "source": report.source,
                "model": report.model_name,
                "fallback_used": report.source == "FALLBACK",
                "ai_response": report.payload,
                "note": (
                    "AI output explains deterministic simulation results. "
                    "It is not an official emergency instruction."
                ),
            }
        )


class AIResponseView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk):
        scenario = get_object_or_404(Scenario, pk=pk)
        report = latest_ai_report(scenario)
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "report_id": report.id,
                "source": report.source,
                "model": report.model_name,
                "generated_at": report.created_at,
                "ai_response": report.payload,
            }
        )
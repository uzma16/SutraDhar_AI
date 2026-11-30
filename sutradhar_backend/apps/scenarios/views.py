from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.permissions import IsEditorOrReadOnly

from .models import Scenario
from .serializers import ScenarioSerializer, SimulationResultSummarySerializer


class ScenarioViewSet(viewsets.ModelViewSet):
    serializer_class = ScenarioSerializer
    permission_classes = [IsAuthenticated, IsEditorOrReadOnly]
    filterset_fields = ["city"]
    search_fields = ["name"]
    queryset = Scenario.objects.select_related("city", "created_by").order_by("-created_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        scenario = serializer.save(created_by=request.user)
        return Response(
            {
                "success": True,
                "scenario_id": scenario.id,
                "message": "Scenario created successfully.",
                "scenario": ScenarioSerializer(scenario).data,
            },
            status=status.HTTP_201_CREATED,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        return Response(
            {
                "success": True,
                "count": queryset.count(),
                "scenarios": ScenarioSerializer(queryset, many=True).data,
            }
        )

    def retrieve(self, request, *args, **kwargs):
        scenario = self.get_object()
        latest = scenario.latest_result
        return Response(
            {
                "success": True,
                "scenario": ScenarioSerializer(scenario).data,
                "latest_result": (
                    SimulationResultSummarySerializer(latest).data if latest else None
                ),
            }
        )

    def destroy(self, request, *args, **kwargs):
        scenario = self.get_object()
        scenario.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
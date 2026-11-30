from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Dependency, Infrastructure
from .serializers import DependencySerializer, InfrastructureSerializer


class InfrastructureViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Infrastructure.objects.select_related("ward", "city").order_by("id")
    serializer_class = InfrastructureSerializer
    filterset_fields = ["city", "ward", "infrastructure_type", "current_status"]
    search_fields = ["name"]

    @action(detail=False, methods=["get"])
    def types(self, request):
        return Response(
            {
                "success": True,
                "types": [
                    {
                        "value": value,
                        "label": label,
                        "description": description,
                    }
                    for value, label, description in [
                        (
                            Infrastructure.Type.POWER_SUBSTATION,
                            "Power Substation",
                            "Grid nodes feeding pumps, hospitals and cooling centres.",
                        ),
                        (
                            Infrastructure.Type.WATER_PUMP,
                            "Water Pump",
                            "Pumping stations whose operation depends on electricity.",
                        ),
                        (
                            Infrastructure.Type.HOSPITAL,
                            "Hospital",
                            "Healthcare facilities with backup power assumptions.",
                        ),
                        (
                            Infrastructure.Type.COOLING_CENTRE,
                            "Cooling Centre",
                            "Heat-relief facilities with capacity measured in slots.",
                        ),
                    ]
                ],
            }
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        data = InfrastructureSerializer(instance).data
        data["dependencies"] = {
            "outgoing": DependencySerializer(
                instance.outgoing_dependencies.select_related(
                    "source_infrastructure", "target_infrastructure"
                ),
                many=True,
            ).data,
            "incoming": DependencySerializer(
                instance.incoming_dependencies.select_related(
                    "source_infrastructure", "target_infrastructure"
                ),
                many=True,
            ).data,
        }
        return Response({"success": True, "infrastructure": data})
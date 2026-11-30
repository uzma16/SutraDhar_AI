from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.infrastructure.models import Dependency, Infrastructure, ResourceInventory
from apps.infrastructure.serializers import (
    DependencySerializer,
    InfrastructureSerializer,
    ResourceInventorySerializer,
)

from .models import City
from .serializers import CityDetailSerializer, CitySerializer, WardSerializer
from .services import fetch_weather


class CityViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = City.objects.all().order_by("id")
    serializer_class = CitySerializer
    filterset_fields = ["state", "country"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CityDetailSerializer
        return CitySerializer

    def _city(self):
        return get_object_or_404(City, pk=self.kwargs["pk"])

    @action(detail=True, methods=["get"])
    def wards(self, request, pk=None):
        city = self._city()
        return Response(
            {
                "success": True,
                "city": CitySerializer(city).data,
                "wards": WardSerializer(city.wards.all(), many=True).data,
            }
        )

    @action(detail=True, methods=["get"])
    def infrastructure(self, request, pk=None):
        city = self._city()
        queryset = Infrastructure.objects.filter(city=city).select_related("ward")
        infra_type = request.query_params.get("type")
        if infra_type:
            queryset = queryset.filter(infrastructure_type=infra_type)
        return Response(
            {
                "success": True,
                "city_id": city.id,
                "count": queryset.count(),
                "infrastructure": InfrastructureSerializer(queryset, many=True).data,
            }
        )

    @action(detail=True, methods=["get"])
    def dependencies(self, request, pk=None):
        city = self._city()
        queryset = (
            Dependency.objects.filter(source_infrastructure__city=city)
            .select_related("source_infrastructure", "target_infrastructure")
        )
        return Response(
            {
                "success": True,
                "city_id": city.id,
                "count": queryset.count(),
                "dependencies": DependencySerializer(queryset, many=True).data,
            }
        )

    @action(detail=True, methods=["get"], url_path="dependency-graph")
    def dependency_graph(self, request, pk=None):
        city = self._city()
        nodes = Infrastructure.objects.filter(city=city).select_related("ward")
        edges = Dependency.objects.filter(source_infrastructure__city=city).select_related(
            "source_infrastructure", "target_infrastructure"
        )
        return Response(
            {
                "success": True,
                "city_id": city.id,
                "graph": {
                    "directed": True,
                    "nodes": [
                        {
                            "id": node.id,
                            "name": node.name,
                            "infrastructure_type": node.infrastructure_type,
                            "ward_id": node.ward_id,
                            "ward_code": node.ward.ward_code,
                            "criticality_score": node.criticality_score,
                            "current_status": node.current_status,
                            "latitude": node.latitude,
                            "longitude": node.longitude,
                        }
                        for node in nodes
                    ],
                    "edges": [
                        {
                            "id": edge.id,
                            "source": edge.source_infrastructure_id,
                            "target": edge.target_infrastructure_id,
                            "dependency_type": edge.dependency_type,
                            "dependency_strength": edge.dependency_strength,
                            "impact_multiplier": edge.impact_multiplier,
                            "description": edge.description,
                        }
                        for edge in edges
                    ],
                },
            }
        )

    @action(detail=True, methods=["get"])
    def resources(self, request, pk=None):
        city = self._city()
        resources = ResourceInventory.objects.filter(city=city)
        return Response(
            {
                "success": True,
                "city_id": city.id,
                "resources": ResourceInventorySerializer(resources, many=True).data,
            }
        )

    @action(detail=True, methods=["get"])
    def weather(self, request, pk=None):
        city = self._city()
        return Response({"success": True, "city_id": city.id, "weather": fetch_weather(city)})
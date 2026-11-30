from rest_framework import serializers

from .models import Dependency, Infrastructure, ResourceInventory


class InfrastructureSerializer(serializers.ModelSerializer):
    city_id = serializers.IntegerField(read_only=True)
    ward_id = serializers.IntegerField(read_only=True)
    ward_code = serializers.CharField(source="ward.ward_code", read_only=True)
    ward_name = serializers.CharField(source="ward.name", read_only=True)

    class Meta:
        model = Infrastructure
        fields = [
            "id",
            "city_id",
            "ward_id",
            "ward_code",
            "ward_name",
            "name",
            "infrastructure_type",
            "latitude",
            "longitude",
            "capacity",
            "current_status",
            "criticality_score",
            "backup_capacity",
            "metadata",
            "is_synthetic",
        ]


class DependencySerializer(serializers.ModelSerializer):
    source_name = serializers.CharField(
        source="source_infrastructure.name", read_only=True
    )
    target_name = serializers.CharField(
        source="target_infrastructure.name", read_only=True
    )
    source_id = serializers.IntegerField(source="source_infrastructure_id", read_only=True)
    target_id = serializers.IntegerField(source="target_infrastructure_id", read_only=True)

    class Meta:
        model = Dependency
        fields = [
            "id",
            "source_id",
            "source_name",
            "target_id",
            "target_name",
            "dependency_type",
            "dependency_strength",
            "impact_multiplier",
            "description",
        ]


class ResourceInventorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ResourceInventory
        fields = [
            "id",
            "city_id",
            "resource_type",
            "available_quantity",
            "unit",
            "updated_at",
        ]
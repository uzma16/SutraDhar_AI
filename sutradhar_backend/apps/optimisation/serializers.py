from rest_framework import serializers

from apps.scenarios.models import Intervention


class InterventionSerializer(serializers.ModelSerializer):
    ward_id = serializers.IntegerField(read_only=True)
    ward_code = serializers.CharField(source="ward.ward_code", read_only=True)
    ward_name = serializers.CharField(source="ward.name", read_only=True)

    class Meta:
        model = Intervention
        fields = [
            "id",
            "scenario_id",
            "ward_id",
            "ward_code",
            "ward_name",
            "intervention_type",
            "resource_quantity",
            "priority",
            "recommendation",
            "expected_modelled_impact_reduction",
            "created_at",
        ]
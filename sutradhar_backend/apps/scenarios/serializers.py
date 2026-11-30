from rest_framework import serializers

from apps.cities.models import City

from .models import Scenario, SimulationResult


ALLOWED_CONFIGURATION_KEYS = {
    "apply_interventions",
    "weather_source",
    "notes",
    "custom_disruption",
}


class ScenarioSerializer(serializers.ModelSerializer):
    city_id = serializers.PrimaryKeyRelatedField(queryset=City.objects.all(), source="city")
    city_name = serializers.CharField(source="city.name", read_only=True)
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=None
    )

    class Meta:
        model = Scenario
        fields = [
            "id",
            "city_id",
            "city_name",
            "created_by_username",
            "name",
            "temperature",
            "duration_days",
            "heat_severity",
            "power_disruption_percentage",
            "water_reduction_percentage",
            "hospital_capacity_reduction_percentage",
            "scenario_configuration",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_scenario_configuration(self, value):
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("scenario_configuration must be a JSON object.")
        unknown = set(value) - ALLOWED_CONFIGURATION_KEYS
        if unknown:
            raise serializers.ValidationError(
                f"Unsupported configuration keys: {', '.join(sorted(unknown))}. "
                f"Allowed keys: {', '.join(sorted(ALLOWED_CONFIGURATION_KEYS))}."
            )
        if "apply_interventions" in value and not isinstance(value["apply_interventions"], bool):
            raise serializers.ValidationError("apply_interventions must be a boolean.")
        return value

    def validate(self, attrs):
        temperature = attrs.get("temperature", getattr(self.instance, "temperature", None))
        severity = attrs.get("heat_severity", getattr(self.instance, "heat_severity", None))
        if temperature is not None and severity:
            expected = (
                "EXTREME" if temperature >= 45
                else "HIGH" if temperature >= 40
                else "MODERATE" if temperature >= 35
                else "NORMAL"
            )
            if severity == "EXTREME" and temperature < 40:
                raise serializers.ValidationError(
                    {"heat_severity": "EXTREME severity requires a temperature of at least 40°C."}
                )
            if severity != expected and temperature >= 45:
                raise serializers.ValidationError(
                    {"heat_severity": "Temperatures at or above 45°C must use EXTREME severity."}
                )
        return attrs


class SimulationResultSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationResult
        fields = [
            "id",
            "simulation_status",
            "overall_severity",
            "heat_stress",
            "electricity_impact",
            "water_impact",
            "healthcare_impact",
            "population_exposure",
            "vulnerable_population_exposure",
            "created_at",
        ]


class SimulationResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationResult
        fields = [
            "id",
            "scenario_id",
            "simulation_status",
            "overall_severity",
            "heat_stress",
            "electricity_impact",
            "water_impact",
            "healthcare_impact",
            "population_exposure",
            "vulnerable_population_exposure",
            "results",
            "assumptions",
            "created_at",
        ]
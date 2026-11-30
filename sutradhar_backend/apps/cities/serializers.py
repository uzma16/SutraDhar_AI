from rest_framework import serializers

from .models import City, Ward


class WardSerializer(serializers.ModelSerializer):
    city_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Ward
        fields = [
            "id",
            "city_id",
            "name",
            "ward_code",
            "zone_name",
            "zone_code",
            "population",
            "latitude",
            "longitude",
            "boundary",
            "heat_island",
            "vulnerability_score",
            "population_density",
            "elderly_population_percentage",
            "outdoor_worker_percentage",
            "cooling_access_percentage",
            "is_synthetic",
        ]


class CitySerializer(serializers.ModelSerializer):
    wards_count = serializers.IntegerField(source="wards.count", read_only=True)

    class Meta:
        model = City
        fields = [
            "id",
            "name",
            "state",
            "country",
            "latitude",
            "longitude",
            "population",
            "description",
            "is_synthetic",
            "wards_count",
        ]


class CityDetailSerializer(CitySerializer):
    wards = WardSerializer(many=True, read_only=True)

    class Meta(CitySerializer.Meta):
        fields = CitySerializer.Meta.fields + ["wards"]
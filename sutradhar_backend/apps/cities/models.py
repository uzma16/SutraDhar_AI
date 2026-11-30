from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class City(models.Model):
    name = models.CharField(max_length=120)
    state = models.CharField(max_length=120, blank=True)
    country = models.CharField(max_length=120, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    population = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    is_synthetic = models.BooleanField(
        default=True, help_text="All demonstration infrastructure data is fictional."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "cities"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["name", "state", "country"], name="unique_city")]

    def __str__(self):
        return f"{self.name}, {self.state}" if self.state else self.name


class Ward(models.Model):
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name="wards")
    name = models.CharField(max_length=120)
    ward_code = models.CharField(max_length=20)
    zone_name = models.CharField(max_length=80, blank=True)
    zone_code = models.CharField(max_length=12, blank=True)
    population = models.PositiveIntegerField(default=0)
    latitude = models.FloatField()
    longitude = models.FloatField()
    boundary = models.JSONField(
        default=dict,
        blank=True,
        help_text="GeoJSON Polygon geometry in WGS84 used by the digital-twin map.",
    )
    heat_island = models.FloatField(
        default=0,
        help_text="Surface urban heat island intensity (deg C) from the SUHII analysis grid.",
    )
    vulnerability_score = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    population_density = models.FloatField(
        default=0, help_text="Residents per square kilometre (illustrative)."
    )
    elderly_population_percentage = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    outdoor_worker_percentage = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    cooling_access_percentage = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ward_code"]
        constraints = [
            models.UniqueConstraint(fields=["city", "ward_code"], name="unique_ward_code_per_city")
        ]

    def __str__(self):
        return f"{self.ward_code} – {self.name}"
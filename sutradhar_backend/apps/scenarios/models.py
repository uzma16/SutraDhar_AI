from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Scenario(models.Model):
    class HeatSeverity(models.TextChoices):
        NORMAL = "NORMAL", "Normal"
        MODERATE = "MODERATE", "Moderate"
        HIGH = "HIGH", "High"
        EXTREME = "EXTREME", "Extreme"

    city = models.ForeignKey(
        "cities.City", on_delete=models.CASCADE, related_name="scenarios"
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scenarios",
    )
    name = models.CharField(max_length=150)
    temperature = models.FloatField(
        validators=[MinValueValidator(-10), MaxValueValidator(60)]
    )
    duration_days = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(14)]
    )
    heat_severity = models.CharField(
        max_length=20, choices=HeatSeverity.choices, default=HeatSeverity.HIGH
    )
    power_disruption_percentage = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    water_reduction_percentage = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    hospital_capacity_reduction_percentage = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    scenario_configuration = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.city.name}, {self.temperature}°C)"

    @property
    def latest_result(self):
        return self.results.order_by("-created_at").first()

    @property
    def applies_interventions(self) -> bool:
        return bool(self.scenario_configuration.get("apply_interventions", True))


# Imported here so Django registers the result and intervention models.
from .simulation_models import Intervention, SimulationResult  # noqa: E402,F401
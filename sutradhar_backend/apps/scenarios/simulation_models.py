from django.db import models


class SimulationResult(models.Model):
    class Status(models.TextChoices):
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    scenario = models.ForeignKey(
        "scenarios.Scenario", on_delete=models.CASCADE, related_name="results"
    )
    simulation_status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.COMPLETED
    )
    overall_severity = models.FloatField(default=0)
    heat_stress = models.FloatField(default=0)
    electricity_impact = models.FloatField(default=0)
    water_impact = models.FloatField(default=0)
    healthcare_impact = models.FloatField(default=0)
    population_exposure = models.PositiveIntegerField(default=0)
    vulnerable_population_exposure = models.PositiveIntegerField(default=0)
    results = models.JSONField(default=dict)
    assumptions = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["scenario"], name="unique_result_per_scenario")
        ]

    def __str__(self):
        return f"SimulationResult #{self.pk} for scenario {self.scenario_id}"


class Intervention(models.Model):
    class Type(models.TextChoices):
        WATER_TANKER = "WATER_TANKER", "Water Tanker Deployment"
        BACKUP_GENERATOR = "BACKUP_GENERATOR", "Backup Generator Deployment"
        COOLING_CENTRE_SLOTS = "COOLING_CENTRE_SLOTS", "Cooling Centre Slots"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MODERATE = "MODERATE", "Moderate"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"

    scenario = models.ForeignKey(
        "scenarios.Scenario", on_delete=models.CASCADE, related_name="interventions"
    )
    ward = models.ForeignKey(
        "cities.Ward", on_delete=models.CASCADE, related_name="interventions"
    )
    intervention_type = models.CharField(max_length=32, choices=Type.choices)
    resource_quantity = models.PositiveIntegerField(default=0)
    priority = models.CharField(max_length=20, choices=Priority.choices)
    recommendation = models.TextField()
    expected_modelled_impact_reduction = models.FloatField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-expected_modelled_impact_reduction", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["scenario", "ward", "intervention_type"],
                name="unique_intervention_per_ward_type",
            )
        ]

    def __str__(self):
        return f"{self.intervention_type} x{self.resource_quantity} → {self.ward.ward_code}"
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Infrastructure(models.Model):
    class Type(models.TextChoices):
        POWER_SUBSTATION = "POWER_SUBSTATION", "Power Substation"
        WATER_PUMP = "WATER_PUMP", "Water Pump"
        HOSPITAL = "HOSPITAL", "Hospital"
        COOLING_CENTRE = "COOLING_CENTRE", "Cooling Centre"

    class Status(models.TextChoices):
        OPERATIONAL = "OPERATIONAL", "Operational"
        DEGRADED = "DEGRADED", "Degraded"
        OFFLINE = "OFFLINE", "Offline"

    city = models.ForeignKey(
        "cities.City", on_delete=models.CASCADE, related_name="infrastructure"
    )
    ward = models.ForeignKey(
        "cities.Ward", on_delete=models.PROTECT, related_name="infrastructure"
    )
    name = models.CharField(max_length=150)
    infrastructure_type = models.CharField(max_length=32, choices=Type.choices)
    latitude = models.FloatField()
    longitude = models.FloatField()
    capacity = models.FloatField(
        default=0, help_text="Illustrative capacity in type-specific units."
    )
    current_status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPERATIONAL
    )
    criticality_score = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    backup_capacity = models.FloatField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Percentage of capacity supported by backup systems (e.g. generator).",
    )
    metadata = models.JSONField(default=dict, blank=True)
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["infrastructure_type", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["city", "name", "infrastructure_type"], name="unique_infrastructure_name"
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.infrastructure_type})"


class Dependency(models.Model):
    class Type(models.TextChoices):
        ELECTRICITY = "ELECTRICITY", "Electricity"
        WATER = "WATER", "Water"
        HEALTHCARE = "HEALTHCARE", "Healthcare"
        COOLING = "COOLING", "Cooling"
        OTHER = "OTHER", "Other"

    source_infrastructure = models.ForeignKey(
        Infrastructure, on_delete=models.CASCADE, related_name="outgoing_dependencies"
    )
    target_infrastructure = models.ForeignKey(
        Infrastructure, on_delete=models.CASCADE, related_name="incoming_dependencies"
    )
    dependency_type = models.CharField(max_length=20, choices=Type.choices)
    dependency_strength = models.FloatField(
        default=0.5, validators=[MinValueValidator(0), MaxValueValidator(1)]
    )
    impact_multiplier = models.FloatField(
        default=1.0, validators=[MinValueValidator(0), MaxValueValidator(3)]
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["source_infrastructure", "target_infrastructure", "dependency_type"],
                name="unique_dependency_edge",
            )
        ]

    def clean(self):
        if self.source_infrastructure_id == self.target_infrastructure_id:
            raise ValidationError("An asset cannot depend on itself.")
        if (
            self.source_infrastructure_id
            and self.target_infrastructure_id
            and self.source_infrastructure.city_id != self.target_infrastructure.city_id
        ):
            raise ValidationError("Dependencies must link assets in the same city.")

    def __str__(self):
        return f"{self.source_infrastructure} → {self.target_infrastructure}"


class ResourceInventory(models.Model):
    class Type(models.TextChoices):
        WATER_TANKER = "WATER_TANKER", "Water Tanker"
        BACKUP_GENERATOR = "BACKUP_GENERATOR", "Backup Generator"
        COOLING_CENTRE_SLOT = "COOLING_CENTRE_SLOTS", "Cooling Centre Slots"

    city = models.ForeignKey(
        "cities.City", on_delete=models.CASCADE, related_name="resources"
    )
    resource_type = models.CharField(max_length=32, choices=Type.choices)
    available_quantity = models.PositiveIntegerField(default=0)
    unit = models.CharField(max_length=40, default="units")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["resource_type"]
        verbose_name_plural = "resource inventories"
        constraints = [
            models.UniqueConstraint(fields=["city", "resource_type"], name="unique_city_resource")
        ]

    def __str__(self):
        return f"{self.resource_type}: {self.available_quantity} {self.unit}"
from django.db import models


class AIReport(models.Model):
    class Source(models.TextChoices):
        GEMINI = "GEMINI", "Gemini"
        FALLBACK = "FALLBACK", "Deterministic fallback"

    scenario = models.ForeignKey(
        "scenarios.Scenario", on_delete=models.CASCADE, related_name="ai_reports"
    )
    source = models.CharField(max_length=20, choices=Source.choices)
    model_name = models.CharField(max_length=80, blank=True)
    payload = models.JSONField(default=dict)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"AIReport #{self.pk} ({self.source}) for scenario {self.scenario_id}"
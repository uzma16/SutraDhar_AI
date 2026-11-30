from django.contrib import admin

from .models import Intervention, Scenario, SimulationResult


class InterventionInline(admin.TabularInline):
    model = Intervention
    extra = 0


@admin.register(Scenario)
class ScenarioAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "city", "temperature", "duration_days", "created_at"]
    list_filter = ["city", "heat_severity"]
    search_fields = ["name"]
    inlines = [InterventionInline]


@admin.register(SimulationResult)
class SimulationResultAdmin(admin.ModelAdmin):
    list_display = ["id", "scenario", "overall_severity", "population_exposure", "created_at"]
    readonly_fields = ["results", "assumptions"]


@admin.register(Intervention)
class InterventionAdmin(admin.ModelAdmin):
    list_display = ["id", "scenario", "ward", "intervention_type", "resource_quantity", "priority"]
    list_filter = ["intervention_type", "priority"]
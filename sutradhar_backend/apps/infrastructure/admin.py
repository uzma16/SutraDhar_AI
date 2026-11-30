from django.contrib import admin

from .models import Dependency, Infrastructure, ResourceInventory


@admin.register(Infrastructure)
class InfrastructureAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "infrastructure_type", "city", "ward", "criticality_score"]
    list_filter = ["infrastructure_type", "current_status", "city"]
    search_fields = ["name"]


@admin.register(Dependency)
class DependencyAdmin(admin.ModelAdmin):
    list_display = ["id", "source_infrastructure", "target_infrastructure", "dependency_type"]
    list_filter = ["dependency_type"]


@admin.register(ResourceInventory)
class ResourceInventoryAdmin(admin.ModelAdmin):
    list_display = ["city", "resource_type", "available_quantity", "unit"]
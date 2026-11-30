from django.contrib import admin

from .models import City, Ward


class WardInline(admin.TabularInline):
    model = Ward
    extra = 0


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "state", "population", "is_synthetic"]
    search_fields = ["name", "state"]
    inlines = [WardInline]


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ["ward_code", "name", "city", "population", "vulnerability_score"]
    list_filter = ["city"]
    search_fields = ["name", "ward_code"]
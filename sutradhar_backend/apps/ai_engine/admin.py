from django.contrib import admin

from .models import AIReport


@admin.register(AIReport)
class AIReportAdmin(admin.ModelAdmin):
    list_display = ["id", "scenario", "source", "model_name", "created_at"]
    list_filter = ["source"]
    readonly_fields = ["payload"]
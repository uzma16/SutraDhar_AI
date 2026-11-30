from django.urls import path

from .views import ScenarioComparisonView

urlpatterns = [
    path("scenarios/compare/", ScenarioComparisonView.as_view(), name="scenario-compare"),
]
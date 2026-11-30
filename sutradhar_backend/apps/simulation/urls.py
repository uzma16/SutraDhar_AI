from django.urls import path

from .views import (
    CascadingPathwaysView,
    ImpactAnalysisView,
    RunSimulationView,
    SimulationResultView,
    WardImpactsView,
)

urlpatterns = [
    path("scenarios/<int:pk>/run/", RunSimulationView.as_view(), name="scenario-run"),
    path("scenarios/<int:pk>/results/", SimulationResultView.as_view(), name="scenario-results"),
    path(
        "scenarios/<int:pk>/impact-analysis/",
        ImpactAnalysisView.as_view(),
        name="scenario-impact-analysis",
    ),
    path(
        "scenarios/<int:pk>/ward-impacts/",
        WardImpactsView.as_view(),
        name="scenario-ward-impacts",
    ),
    path(
        "scenarios/<int:pk>/cascading-pathways/",
        CascadingPathwaysView.as_view(),
        name="scenario-cascading-pathways",
    ),
]
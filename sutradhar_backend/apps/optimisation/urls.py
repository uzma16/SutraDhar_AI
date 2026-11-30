from django.urls import path

from .views import InterventionsView, OptimiseResourcesView

urlpatterns = [
    path(
        "scenarios/<int:pk>/optimise-resources/",
        OptimiseResourcesView.as_view(),
        name="scenario-optimise-resources",
    ),
    path(
        "scenarios/<int:pk>/interventions/",
        InterventionsView.as_view(),
        name="scenario-interventions",
    ),
]
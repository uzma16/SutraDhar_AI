from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.common.views import api_root, health_check

urlpatterns = [
    path("", api_root, name="api-root"),
    path("admin/", admin.site.urls),
    path("api/v1/health/", health_check, name="health-check"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.cities.urls")),
    path("api/v1/", include("apps.infrastructure.urls")),
    # Registered before the scenario router so that /scenarios/compare/ is not
    # captured as a scenario detail lookup.
    path("api/v1/", include("apps.comparisons.urls")),
    path("api/v1/", include("apps.scenarios.urls")),
    path("api/v1/", include("apps.simulation.urls")),
    path("api/v1/", include("apps.optimisation.urls")),
    path("api/v1/", include("apps.ai_engine.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]
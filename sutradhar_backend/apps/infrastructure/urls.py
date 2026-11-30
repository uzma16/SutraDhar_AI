from rest_framework.routers import DefaultRouter

from .views import InfrastructureViewSet

router = DefaultRouter()
router.register("infrastructure", InfrastructureViewSet, basename="infrastructure")

urlpatterns = router.urls
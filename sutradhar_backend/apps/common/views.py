from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@extend_schema(responses={200: OpenApiTypes.OBJECT})
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response(
        {
            "success": True,
            "service": "sutradhar-ai-backend",
            "status": "ok",
            "data_classification": "Demonstration backend. Simulation outputs are illustrative.",
        }
    )


@extend_schema(responses={200: OpenApiTypes.OBJECT})
@api_view(["GET"])
@permission_classes([AllowAny])
def api_root(request):
    return Response(
        {
            "service": "SUTRADHAR AI – Cascading Crisis Intelligence API",
            "version": "1.0.0",
            "docs": "/api/docs/",
            "schema": "/api/schema/",
            "health": "/api/v1/health/",
            "auth": [
                "POST /api/v1/auth/register/",
                "POST /api/v1/auth/login/",
                "POST /api/v1/auth/refresh/",
                "GET  /api/v1/auth/profile/",
            ],
            "notice": "All demonstration data and simulated impact values are illustrative.",
        }
    )
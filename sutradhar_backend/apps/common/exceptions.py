from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ApiError(APIException):
    """Domain error carrying a stable machine readable code."""

    def __init__(self, message, code="api_error", status_code=status.HTTP_400_BAD_REQUEST, details=None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message, code=code)
        self.status_code = status_code


def _normalise_details(detail):
    if isinstance(detail, dict):
        return {key: _normalise_details(value) for key, value in detail.items()}
    if isinstance(detail, list):
        return [_normalise_details(item) for item in detail]
    return str(detail)


def api_exception_handler(exc, context):
    if isinstance(exc, ApiError):
        return Response(
            {
                "success": False,
                "error": {"code": exc.code, "message": exc.message, "details": exc.details},
            },
            status=exc.status_code,
        )

    response = exception_handler(exc, context)
    if response is None:
        return None

    code = "error"
    message = "Request failed."
    details = {}

    if isinstance(exc, ValidationError):
        code, message = "validation_error", "One or more fields are invalid."
        details = _normalise_details(response.data)
    elif isinstance(exc, NotFound):
        code, message = "not_found", "The requested resource was not found."
    elif isinstance(exc, PermissionDenied):
        code, message = "permission_denied", "You do not have permission to perform this action."
    elif isinstance(exc, NotAuthenticated):
        code, message = "not_authenticated", "Authentication credentials were not provided or are invalid."
    elif isinstance(exc, Throttled):
        code = "throttled"
        message = f"Request rate limit exceeded. Retry in {exc.wait}s."
        details = {"retry_after_seconds": exc.wait}
    else:
        details = _normalise_details(response.data)

    response.data = {"success": False, "error": {"code": code, "message": message, "details": details}}
    return response
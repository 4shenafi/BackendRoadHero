"""
Custom exception handler for consistent API error responses.

All errors follow:
{
    "success": false,
    "error_code": "STRING_CODE",
    "message": "Human readable message for the user",
    "details": { "field_name": "Specific validation error" }
}
"""

from rest_framework import exceptions
from rest_framework.views import exception_handler
from rest_framework.response import Response


# Map DRF exception classes to error code strings
_ERROR_CODE_MAP = {
    exceptions.ValidationError: "VALIDATION_ERROR",
    exceptions.ParseError: "PARSE_ERROR",
    exceptions.AuthenticationFailed: "UNAUTHORIZED",
    exceptions.NotAuthenticated: "UNAUTHORIZED",
    exceptions.PermissionDenied: "FORBIDDEN",
    exceptions.NotFound: "NOT_FOUND",
    exceptions.MethodNotAllowed: "METHOD_NOT_ALLOWED",
    exceptions.Throttled: "RATE_LIMITED",
    exceptions.UnsupportedMediaType: "UNSUPPORTED_MEDIA_TYPE",
    exceptions.NotAcceptable: "NOT_ACCEPTABLE",
}


def custom_exception_handler(exc, context):
    """
    Custom DRF exception handler that wraps all errors in the
    standard {success, error_code, message, details} format.
    """
    response = exception_handler(exc, context)

    if response is not None:
        message = _extract_message(response.data)
        details = _extract_details(response.data)
        error_code = _get_error_code(exc, response)

        response.data = {
            "success": False,
            "error_code": error_code,
            "message": message,
            "details": details,
        }

    return response


def _get_error_code(exc, response):
    """Determine the error_code string from the exception type or status code."""
    # Check if exception has a custom error_code attribute (for our custom exceptions)
    if hasattr(exc, "error_code"):
        return exc.error_code

    # Map known exception types
    for exc_class, code in _ERROR_CODE_MAP.items():
        if isinstance(exc, exc_class):
            return code

    # Fallback based on status code
    status_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        429: "RATE_LIMITED",
        500: "INTERNAL_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
    }
    return status_map.get(response.status_code, "UNKNOWN_ERROR")


def _extract_message(data):
    """Extract a human-readable message from DRF error data."""
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        first_key = next(iter(data), None)
        if first_key:
            val = data[first_key]
            if isinstance(val, list) and val:
                return str(val[0])
            return str(val)
    elif isinstance(data, list) and data:
        return str(data[0])
    return "An error occurred."


def _extract_details(data):
    """Extract field-level error details from DRF error data."""
    if isinstance(data, dict):
        # Remove 'detail' key since it's already in message
        details = {k: v for k, v in data.items() if k != "detail"}
        return details if details else None
    return None

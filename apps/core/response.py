"""
Standardized API response helpers.

All API responses follow this format:
    Success: {"success": true, "message": "...", "data": {...}}
    Error:   {"success": false, "error_code": "...", "message": "...", "details": {...}}
"""

from rest_framework.response import Response
from rest_framework import status as http_status


def success_response(data=None, message=None, status=http_status.HTTP_200_OK):
    """Return a standardized success response."""
    return Response(
        {
            "success": True,
            "message": message,
            "data": data,
        },
        status=status,
    )


def error_response(
    message,
    error_code="BAD_REQUEST",
    status=http_status.HTTP_400_BAD_REQUEST,
    details=None,
):
    """Return a standardized error response."""
    return Response(
        {
            "success": False,
            "error_code": error_code,
            "message": message,
            "details": details,
        },
        status=status,
    )

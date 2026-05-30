"""
Custom DRF renderer that ensures ALL responses follow the standard format.

Success:
{
    "success": true,
    "message": "Optional success message",
    "data": { ... }
}

Error (handled by exception handler):
{
    "success": false,
    "error_code": "STRING_CODE",
    "message": "Human readable message",
    "details": { ... }
}

This catches responses from generic views (ListAPIView, RetrieveAPIView, etc.)
that don't use the success_response/error_response helpers.
"""

from rest_framework.renderers import JSONRenderer


class StandardJSONRenderer(JSONRenderer):
    """Wraps all responses in the standard envelope format."""

    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = renderer_context.get("response") if renderer_context else None

        # Already wrapped — skip (checks for our format)
        if isinstance(data, dict) and "success" in data:
            # Both success and error formats have 'success' key
            return super().render(data, accepted_media_type, renderer_context)

        # Determine success based on HTTP status code
        is_success = response is not None and response.status_code < 400

        if is_success:
            wrapped = {
                "success": True,
                "message": None,
                "data": data,
            }
        else:
            # Error responses not caught by exception handler
            wrapped = {
                "success": False,
                "error_code": "UNKNOWN_ERROR",
                "message": "An error occurred.",
                "details": data if isinstance(data, dict) else None,
            }

        return super().render(wrapped, accepted_media_type, renderer_context)

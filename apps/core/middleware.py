"""
Custom middleware for structured logging, input sanitization, and rate limiting.
"""

import logging
import time
import uuid

from django.conf import settings
from django.http import JsonResponse

logger = logging.getLogger("apps.core.middleware")


class RequestLoggingMiddleware:
    """
    Structured request/response logging.
    Logs: method, path, status, duration, user, IP.
    Excludes health-check and static paths from logging.
    """

    EXCLUDED_PATHS = ("/health", "/readiness", "/static/", "/media/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if any(request.path.startswith(p) for p in self.EXCLUDED_PATHS):
            return self.get_response(request)

        request_id = str(uuid.uuid4())[:8]
        request.request_id = request_id
        start = time.monotonic()

        response = self.get_response(request)

        duration_ms = round((time.monotonic() - start) * 1000, 1)
        user_id = getattr(request.user, "pk", None) if hasattr(request, "user") else None

        log_data = {
            "rid": request_id,
            "method": request.method,
            "path": request.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
            "user_id": user_id,
            "ip": _get_client_ip(request),
        }

        if response.status_code >= 500:
            logger.error("request", extra=log_data)
        elif response.status_code >= 400:
            logger.warning("request", extra=log_data)
        else:
            logger.info("request", extra=log_data)

        response["X-Request-Id"] = request_id
        return response


class InputSanitizationMiddleware:
    """
    Strips leading/trailing whitespace from all string values in request.data.
    Only applies to POST/PUT/PATCH with JSON bodies.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method in ("POST", "PUT", "PATCH") and hasattr(request, "data"):
            try:
                _strip_data(request.data)
            except Exception:
                pass  # Don't break request on sanitization failure
        return None


class SimpleRateLimitMiddleware:
    """
    Simple in-memory rate limiter for expensive endpoints.
    Uses Django's cache framework (Redis in prod).

    Rate limits are defined per path prefix in settings.RATE_LIMITS.
    Example:
        RATE_LIMITS = {
            "/api/v1/driver/ai/": {"calls": 5, "period": 60},
            "/api/v1/driver/wallet/topup/": {"calls": 10, "period": 60},
        }
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.rate_limits = getattr(settings, "RATE_LIMITS", {})

    def __call__(self, request):
        if not self.rate_limits:
            return self.get_response(request)

        for path_prefix, limits in self.rate_limits.items():
            if request.path.startswith(path_prefix):
                if not self._check_rate(request, path_prefix, limits):
                    return JsonResponse(
                        {
                            "success": False,
                            "message": "Rate limit exceeded. Please try again later.",
                            "error_code": "RATE_LIMITED",
                        },
                        status=429,
                    )
                break

        return self.get_response(request)

    def _check_rate(self, request, path_prefix, limits):
        from django.core.cache import cache

        user_id = getattr(request.user, "pk", None) if hasattr(request, "user") else None
        ip = _get_client_ip(request)
        key = f"ratelimit:{path_prefix}:{user_id or ip}"

        calls = limits.get("calls", 30)
        period = limits.get("period", 60)

        current = cache.get(key, 0)
        if current >= calls:
            return False

        cache.set(key, current + 1, timeout=period)
        return True


def _get_client_ip(request):
    """Extract client IP, preferring X-Forwarded-For behind proxy."""
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def _strip_data(data):
    """Recursively strip whitespace from string values in dict/list."""
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, str):
                data[key] = value.strip()
            elif isinstance(value, (dict, list)):
                _strip_data(value)
    elif isinstance(data, list):
        for i, item in enumerate(data):
            if isinstance(item, str):
                data[i] = item.strip()
            elif isinstance(item, (dict, list)):
                _strip_data(item)

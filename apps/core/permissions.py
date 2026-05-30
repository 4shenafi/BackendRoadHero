"""
Custom permission classes for role-based access control.
"""

from rest_framework.permissions import BasePermission


class IsDriver(BasePermission):
    """Allow access only to users with the DRIVER role."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "DRIVER"
        )


class IsProvider(BasePermission):
    """Allow access to service providers."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "SERVICE_PROVIDER"
        )


class IsVerifiedProvider(BasePermission):
    """Allow access only to verified providers with approved accounts."""

    def has_permission(self, request, view):
        if not (
            request.user
            and request.user.is_authenticated
            and request.user.role == "SERVICE_PROVIDER"
        ):
            return False

        profile = getattr(request.user, "provider_profile", None)
        return profile is not None and profile.verification_status == "APPROVED"


class IsAdmin(BasePermission):
    """Allow access only to administrators."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "ADMIN"
        )


class IsDriverOrProvider(BasePermission):
    """Allow access to both drivers and providers."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in ("DRIVER", "SERVICE_PROVIDER")
        )


class IsTechnician(BasePermission):
    """Allow access only to users with the TECHNICIAN role."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "TECHNICIAN"
        )


class IsProviderOrTechnician(BasePermission):
    """Allow access to both providers and technicians."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in ("SERVICE_PROVIDER", "TECHNICIAN")
        )

"""API permissions - X-API-Key or Authorization: Bearer for internal API."""

from rest_framework import permissions
from rest_framework.exceptions import APIException, AuthenticationFailed


class ServiceUnavailable(APIException):
    status_code = 503


class InternalApiKeyPermission(permissions.BasePermission):
    """Require X-API-Key or Authorization: Bearer header matching INTERNAL_API_KEY."""

    def has_permission(self, request, view):
        from django.conf import settings
        expected = getattr(settings, "INTERNAL_API_KEY", "") or ""
        if not expected:
            raise ServiceUnavailable("internal API not configured")
        key = request.META.get("HTTP_X_API_KEY") or ""
        auth = request.META.get("HTTP_AUTHORIZATION") or ""
        if auth.startswith("Bearer "):
            key = auth[7:].strip()
        if key != expected:
            raise AuthenticationFailed("unauthorized")
        return True

"""Role helpers and decorators for Cyberlounge vs Marketplace."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

ROLE_CYBERLOUNGE = "cyberlounge"
ROLE_MARKETPLACE = "marketplace"
ROLE_SUDO = "sudo"


def is_sudo(user):
    """User has full access: dashboard, shift reports, products, orders."""
    if not user or not user.is_authenticated:
        return False
    return user.is_superuser or user.groups.filter(name=ROLE_SUDO).exists()


def is_cyberlounge(user):
    if not user or not user.is_authenticated:
        return False
    return is_sudo(user) or user.groups.filter(name=ROLE_CYBERLOUNGE).exists()


def is_marketplace(user):
    if not user or not user.is_authenticated:
        return False
    return is_sudo(user) or user.groups.filter(name=ROLE_MARKETPLACE).exists()


def require_cyberlounge(view_func):
    """Restrict view to Cyberlounge or sudo."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if is_cyberlounge(request.user):
            return view_func(request, *args, **kwargs)
        if is_marketplace(request.user):
            return redirect("app:products")
        return redirect("app:role_redirect")

    return _wrapped


def require_marketplace(view_func):
    """Restrict view to Marketplace or sudo."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if is_marketplace(request.user):
            return view_func(request, *args, **kwargs)
        if is_cyberlounge(request.user):
            return redirect("app:cyberlounge_dashboard")
        return redirect("app:role_redirect")

    return _wrapped

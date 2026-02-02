"""Template context processors for role-based UI."""

from .utils import is_cyberlounge, is_marketplace, is_sudo


def role_context(request):
    """Add is_cyberlounge, is_marketplace, is_sudo to template context."""
    user = getattr(request, "user", None)
    return {
        "is_cyberlounge": is_cyberlounge(user),
        "is_marketplace": is_marketplace(user),
        "is_sudo": is_sudo(user),
    }

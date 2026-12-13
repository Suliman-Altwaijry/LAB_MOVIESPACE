from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def can_manage(user, perm):
    """Catalog changes need a staff account that also holds the model permission."""
    return user.is_authenticated and user.is_staff and user.has_perm(perm)


def staff_permission_required(perm):
    """Guests are sent to log in; signed-in users without the permission get 403."""

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not can_manage(request.user, perm):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator

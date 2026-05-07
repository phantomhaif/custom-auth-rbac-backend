"""Authorization helpers.

The single entry point views use is `check_permission(user, element, action)`,
which returns one of:

    "denied"    — no permission at all (HTTP 403)
    "own"       — user may act on records they own (filter by owner_id)
    "all"       — user may act on every record

Action is one of: "read", "create", "update", "delete".

Mapping of (action -> own_flag, all_flag):
    read   -> read_permission,   read_all_permission
    create -> create_permission, create_permission   (no "own" notion)
    update -> update_permission, update_all_permission
    delete -> delete_permission, delete_all_permission
"""
from __future__ import annotations

from functools import wraps
from typing import Literal

from rest_framework.response import Response
from rest_framework import status

from .models import AccessRoleRule


Scope = Literal["denied", "own", "all"]
Action = Literal["read", "create", "update", "delete"]


_FIELD_MAP: dict[str, tuple[str, str]] = {
    "read":   ("read_permission",   "read_all_permission"),
    "create": ("create_permission", "create_permission"),
    "update": ("update_permission", "update_all_permission"),
    "delete": ("delete_permission", "delete_all_permission"),
}


def check_permission(user, element_name: str, action: Action) -> Scope:
    if user is None:
        return "denied"
    if action not in _FIELD_MAP:
        return "denied"

    own_field, all_field = _FIELD_MAP[action]
    try:
        rule = AccessRoleRule.objects.select_related("element").get(
            role_id=user.role_id, element__name=element_name
        )
    except AccessRoleRule.DoesNotExist:
        return "denied"

    if getattr(rule, all_field, False):
        return "all"
    if getattr(rule, own_field, False):
        return "own" if action != "create" else "all"
    return "denied"


def require_permission(element_name: str, action: Action):
    """Function-view decorator. Sets request.scope to "own" or "all"."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = getattr(request, "user", None)
            if user is None:
                return Response(
                    {"detail": "Authentication credentials were not provided or are invalid."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            scope = check_permission(user, element_name, action)
            if scope == "denied":
                return Response(
                    {"detail": "Forbidden: you do not have permission to perform this action."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            request.permission_scope = scope
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator

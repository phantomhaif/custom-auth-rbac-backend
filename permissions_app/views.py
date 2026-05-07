"""Admin API for managing roles, business elements, and access rules.

All endpoints require the caller to have `update_all_permission` on the
`access_rules` business element — that is the marker we use for "is admin
of the access-control subsystem". By default only the `admin` role has it
(see seed.py).
"""
from __future__ import annotations

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import AccessRoleRule, BusinessElement, Role
from .permissions import require_permission
from .serializers import (
    AccessRoleRuleSerializer,
    BusinessElementSerializer,
    RoleSerializer,
)


# --- Roles ------------------------------------------------------------------

@api_view(["GET", "POST"])
@require_permission("access_rules", "read")
def roles_list(request):
    if request.method == "GET":
        return Response(RoleSerializer(Role.objects.all(), many=True).data)

    # POST requires update_all (treat as admin write)
    if request.permission_scope != "all":
        return Response(
            {"detail": "Forbidden: admin scope required."},
            status=status.HTTP_403_FORBIDDEN,
        )
    serializer = RoleSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@require_permission("access_rules", "read")
def role_detail(request, pk: int):
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "GET":
        return Response(RoleSerializer(role).data)

    if request.permission_scope != "all":
        return Response(
            {"detail": "Forbidden: admin scope required."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "PATCH":
        serializer = RoleSerializer(role, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    role.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# --- Business elements ------------------------------------------------------

@api_view(["GET", "POST"])
@require_permission("access_rules", "read")
def elements_list(request):
    if request.method == "GET":
        return Response(
            BusinessElementSerializer(BusinessElement.objects.all(), many=True).data
        )

    if request.permission_scope != "all":
        return Response(
            {"detail": "Forbidden: admin scope required."},
            status=status.HTTP_403_FORBIDDEN,
        )
    serializer = BusinessElementSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@require_permission("access_rules", "read")
def element_detail(request, pk: int):
    try:
        element = BusinessElement.objects.get(pk=pk)
    except BusinessElement.DoesNotExist:
        return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "GET":
        return Response(BusinessElementSerializer(element).data)

    if request.permission_scope != "all":
        return Response(
            {"detail": "Forbidden: admin scope required."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "PATCH":
        serializer = BusinessElementSerializer(element, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    element.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# --- Access rules -----------------------------------------------------------

@api_view(["GET", "POST"])
@require_permission("access_rules", "read")
def rules_list(request):
    if request.method == "GET":
        rules = AccessRoleRule.objects.select_related("role", "element").all()
        return Response(AccessRoleRuleSerializer(rules, many=True).data)

    if request.permission_scope != "all":
        return Response(
            {"detail": "Forbidden: admin scope required."},
            status=status.HTTP_403_FORBIDDEN,
        )
    serializer = AccessRoleRuleSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@require_permission("access_rules", "read")
def rule_detail(request, pk: int):
    try:
        rule = AccessRoleRule.objects.select_related("role", "element").get(pk=pk)
    except AccessRoleRule.DoesNotExist:
        return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "GET":
        return Response(AccessRoleRuleSerializer(rule).data)

    if request.permission_scope != "all":
        return Response(
            {"detail": "Forbidden: admin scope required."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "PATCH":
        serializer = AccessRoleRuleSerializer(rule, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    rule.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)

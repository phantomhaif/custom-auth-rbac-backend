"""Auth views: register, login, logout, profile, soft-delete."""
from __future__ import annotations

import datetime as dt

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings

from permissions_app.models import Role
from .auth_utils import hash_password, verify_password, issue_access_token
from .models import Session, User
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserPublicSerializer,
    UserUpdateSerializer,
)


DEFAULT_USER_ROLE = "user"


def _require_auth(request):
    """Helper that returns a 401 Response if request.user is missing."""
    if getattr(request, "user", None) is None:
        return Response(
            {"detail": "Authentication credentials were not provided or are invalid."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    return None


@api_view(["POST"])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    try:
        role = Role.objects.get(name=DEFAULT_USER_ROLE)
    except Role.DoesNotExist:
        return Response(
            {"detail": f"Default role '{DEFAULT_USER_ROLE}' is not configured. "
                       "Run `python manage.py seed` first."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    user = User.objects.create(
        first_name=data["first_name"],
        last_name=data["last_name"],
        patronymic=data.get("patronymic", "") or "",
        email=data["email"],
        password_hash=hash_password(data["password"]),
        role=role,
    )
    return Response(UserPublicSerializer(user).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def login(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    email = serializer.validated_data["email"].strip().lower()
    password = serializer.validated_data["password"]

    # Same response on missing user / wrong password / soft-deleted account —
    # avoids leaking which case it is.
    invalid_response = Response(
        {"detail": "Invalid email or password."},
        status=status.HTTP_401_UNAUTHORIZED,
    )

    try:
        user = User.objects.select_related("role").get(email=email)
    except User.DoesNotExist:
        return invalid_response
    if not user.is_active:
        return invalid_response
    if not verify_password(password, user.password_hash):
        return invalid_response

    session = Session.objects.create(
        user=user,
        expires_at=dt.datetime.now(dt.timezone.utc)
                   + dt.timedelta(minutes=settings.JWT_ACCESS_TTL_MINUTES),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:255],
        ip_address=request.META.get("REMOTE_ADDR") or None,
    )
    token, expires_at = issue_access_token(user.id, session.jti)

    return Response(
        {
            "access_token": token,
            "token_type": "Bearer",
            "expires_at": expires_at.isoformat(),
            "user": UserPublicSerializer(user).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
def logout(request):
    if (resp := _require_auth(request)) is not None:
        return resp
    session = getattr(request, "auth_session", None)
    if session is not None and session.is_active:
        session.is_active = False
        session.save(update_fields=["is_active"])
    return Response({"detail": "Logged out."}, status=status.HTTP_200_OK)


@api_view(["GET", "PATCH"])
def me(request):
    if (resp := _require_auth(request)) is not None:
        return resp

    if request.method == "GET":
        return Response(UserPublicSerializer(request.user).data)

    # PATCH
    serializer = UserUpdateSerializer(data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    user: User = request.user
    for field in ("first_name", "last_name", "patronymic"):
        if field in data:
            setattr(user, field, data[field])
    if data.get("password"):
        user.password_hash = hash_password(data["password"])
    user.save()
    return Response(UserPublicSerializer(user).data)


@api_view(["DELETE"])
def delete_me(request):
    """Soft delete: deactivate user and revoke all sessions."""
    if (resp := _require_auth(request)) is not None:
        return resp
    user: User = request.user
    user.is_active = False
    user.save(update_fields=["is_active"])
    Session.objects.filter(user=user, is_active=True).update(is_active=False)
    return Response({"detail": "Account deactivated."}, status=status.HTTP_200_OK)

"""Custom User and Session models.

We deliberately do NOT inherit from django.contrib.auth.models.AbstractUser /
AbstractBaseUser. The User is a plain models.Model — passwords are hashed with
bcrypt (see auth_utils.py), and authentication is performed by our middleware
using JWT tokens that reference a Session row.
"""
import uuid
from django.db import models


class User(models.Model):
    """Application user. Not connected to django.contrib.auth."""

    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    patronymic = models.CharField(max_length=150, blank=True, default="")

    email = models.EmailField(unique=True)
    # bcrypt hash stored as utf-8 string (60 chars typically)
    password_hash = models.CharField(max_length=128)

    role = models.ForeignKey(
        "permissions_app.Role",
        on_delete=models.PROTECT,
        related_name="users",
    )

    # Soft-delete flag. After soft delete user remains in DB but cannot log in.
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users"

    def __str__(self) -> str:
        return f"{self.email} ({self.role_id})"

    @property
    def full_name(self) -> str:
        parts = [self.last_name, self.first_name, self.patronymic]
        return " ".join(p for p in parts if p)


class Session(models.Model):
    """Active JWT session. Stores the JWT `jti` so logout can revoke a token.

    On login: a row is inserted, its UUID is embedded as `jti` claim in the JWT.
    On every request the middleware checks that the session still exists and is
    active. On logout we set is_active=False (token becomes invalid even if it
    has not yet expired).
    """

    jti = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sessions")
    is_active = models.BooleanField(default=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "sessions"
        indexes = [models.Index(fields=["user", "is_active"])]

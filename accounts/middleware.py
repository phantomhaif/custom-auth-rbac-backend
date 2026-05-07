"""JWT authentication middleware + DRF authentication class.

Reads `Authorization: Bearer <token>`, validates the JWT, looks up the matching
Session row, and attaches the resolved User to `request.user`. If anything
fails, request.user is set to None — views are responsible for returning 401
when authentication is required.

We do not raise here: an unauthenticated request to a public endpoint must
still pass through.

The DRF wrapper (`rest_framework.request.Request`) maintains its own .user
property that ignores what middleware put on the underlying HttpRequest unless
a DRF authentication class returns a value. `JWTAuthentication` below does
exactly that: it lifts the user already resolved by the middleware.
"""
from __future__ import annotations

import datetime as dt
import logging

import jwt
from django.utils.deprecation import MiddlewareMixin
from rest_framework.authentication import BaseAuthentication

from .auth_utils import decode_access_token
from .models import Session, User

logger = logging.getLogger(__name__)


class JWTAuthenticationMiddleware(MiddlewareMixin):
    HEADER = "HTTP_AUTHORIZATION"
    PREFIX = "Bearer "

    def process_request(self, request):
        request.user = None
        request.auth_session = None

        raw = request.META.get(self.HEADER, "")
        if not raw.startswith(self.PREFIX):
            return None

        token = raw[len(self.PREFIX):].strip()
        if not token:
            return None

        try:
            payload = decode_access_token(token)
        except jwt.ExpiredSignatureError:
            return None
        except jwt.PyJWTError:
            return None

        jti = payload.get("jti")
        sub = payload.get("sub")
        if not jti or not sub:
            return None

        try:
            session = Session.objects.select_related("user", "user__role").get(jti=jti)
        except Session.DoesNotExist:
            return None

        if not session.is_active:
            return None
        if session.expires_at < dt.datetime.now(dt.timezone.utc):
            return None
        if str(session.user_id) != str(sub):
            return None

        user: User = session.user
        if not user.is_active:
            return None

        request.user = user
        request.auth_session = session
        return None


class JWTAuthentication(BaseAuthentication):
    """DRF auth class that simply lifts the user resolved by the middleware.

    All token validation happens in the middleware; this class only bridges
    the user across to DRF's `Request` wrapper so that `request.user` works
    consistently both for plain Django views and DRF api_views.
    """

    def authenticate(self, request):
        underlying = getattr(request, "_request", request)
        user = getattr(underlying, "user", None)
        if user is None:
            return None
        return (user, getattr(underlying, "auth_session", None))

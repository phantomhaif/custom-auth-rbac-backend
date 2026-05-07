"""Django settings for the custom auth project.

Important: Django's built-in auth (django.contrib.auth) and the framework's
session middleware are intentionally NOT enabled. The app implements its own
authentication (bcrypt + JWT) and authorization (custom RBAC) layers.
"""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-insecure-secret-key-change-me-in-production",
)
JWT_SECRET = os.environ.get("JWT_SECRET", SECRET_KEY)
JWT_ALGORITHM = "HS256"
JWT_ACCESS_TTL_MINUTES = int(os.environ.get("JWT_ACCESS_TTL_MINUTES", "60"))

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"]

# Note: django.contrib.auth and django.contrib.admin are intentionally absent.
# We use Django ORM + DRF only — no built-in auth, no admin site.
INSTALLED_APPS = [
    "django.contrib.contenttypes",  # required by Django ORM
    "rest_framework",
    "accounts",
    "permissions_app",
    "business",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    # No SessionMiddleware / AuthenticationMiddleware — we use our own:
    "accounts.middleware.JWTAuthenticationMiddleware",
]

ROOT_URLCONF = "auth_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    },
]

WSGI_APPLICATION = "auth_project.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
# To use Postgres, set env vars and switch to:
# DATABASES["default"] = {
#     "ENGINE": "django.db.backends.postgresql",
#     "NAME": os.environ["PG_NAME"],
#     "USER": os.environ["PG_USER"],
#     "PASSWORD": os.environ["PG_PASSWORD"],
#     "HOST": os.environ.get("PG_HOST", "localhost"),
#     "PORT": os.environ.get("PG_PORT", "5432"),
# }

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    # All token validation happens in our middleware; this class is only a
    # bridge that exposes the resolved user to DRF's request wrapper.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "accounts.middleware.JWTAuthentication",
    ],
    # No default permission classes — each view declares its own permissions.
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}

"""Populate the database with demo roles, business elements, access rules
and a few users so the system is testable end-to-end.

Usage:  python manage.py seed
"""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.auth_utils import hash_password
from accounts.models import User
from permissions_app.models import AccessRoleRule, BusinessElement, Role


ROLES = [
    ("admin",   "Полный доступ ко всему, включая управление правами"),
    ("manager", "Управляет товарами, заказами, магазинами"),
    ("user",    "Обычный пользователь — работает только со своими записями"),
    ("guest",   "Только чтение публичных ресурсов"),
]

ELEMENTS = [
    ("users",         "Пользователи системы"),
    ("products",      "Каталог товаров"),
    ("orders",        "Заказы"),
    ("shops",         "Магазины"),
    ("access_rules",  "Сами правила доступа (служебный ресурс)"),
]


def _all_perms() -> dict:
    return {f: True for f in AccessRoleRule.PERMISSION_FIELDS}


def _no_perms() -> dict:
    return {f: False for f in AccessRoleRule.PERMISSION_FIELDS}


# (role, element, perm_dict)
RULES: list[tuple[str, str, dict]] = [
    # --- admin: everything everywhere ---
    ("admin", "users",        _all_perms()),
    ("admin", "products",     _all_perms()),
    ("admin", "orders",       _all_perms()),
    ("admin", "shops",        _all_perms()),
    ("admin", "access_rules", _all_perms()),

    # --- manager: full control over business catalogues, no admin rules ---
    ("manager", "products", _all_perms()),
    ("manager", "orders",   _all_perms()),
    ("manager", "shops",    _all_perms()),
    ("manager", "users",    {**_no_perms(), "read_all_permission": True, "read_permission": True}),

    # --- user: CRUD over own records only ---
    ("user", "products", {
        **_no_perms(),
        "read_permission":   True,
        "create_permission": True,
        "update_permission": True,
        "delete_permission": True,
    }),
    ("user", "orders", {
        **_no_perms(),
        "read_permission":   True,
        "create_permission": True,
        "update_permission": True,
        "delete_permission": True,
    }),
    ("user", "shops", {
        **_no_perms(),
        "read_permission": True,    # read own
    }),

    # --- guest: read-only on products & shops, only "all" subset ---
    ("guest", "products", {**_no_perms(), "read_all_permission": True}),
    ("guest", "shops",    {**_no_perms(), "read_all_permission": True}),
]


USERS = [
    # email,            first,  last,    patron,    role,     password
    ("admin@example.com",   "Анна",  "Иванова",   "Сергеевна", "admin",   "admin12345"),
    ("alice@example.com",   "Алиса", "Смирнова",  "",          "user",    "alice12345"),
    ("bob@example.com",     "Борис", "Петров",    "",          "user",    "bob12345"),
    ("manager@example.com", "Мария", "Кузнецова", "",          "manager", "manager12345"),
    ("guest@example.com",   "Глеб",  "Гостев",    "",          "guest",   "guest12345"),
]


class Command(BaseCommand):
    help = "Seed roles, business elements, access rules and demo users."

    @transaction.atomic
    def handle(self, *args, **options):
        roles: dict[str, Role] = {}
        for name, desc in ROLES:
            role, _ = Role.objects.update_or_create(name=name, defaults={"description": desc})
            roles[name] = role

        elements: dict[str, BusinessElement] = {}
        for name, desc in ELEMENTS:
            el, _ = BusinessElement.objects.update_or_create(
                name=name, defaults={"description": desc}
            )
            elements[name] = el

        for role_name, element_name, perms in RULES:
            AccessRoleRule.objects.update_or_create(
                role=roles[role_name],
                element=elements[element_name],
                defaults=perms,
            )

        for email, first, last, patron, role_name, password in USERS:
            User.objects.update_or_create(
                email=email,
                defaults={
                    "first_name":    first,
                    "last_name":     last,
                    "patronymic":    patron,
                    "role":          roles[role_name],
                    "password_hash": hash_password(password),
                    "is_active":     True,
                },
            )

        self.stdout.write(self.style.SUCCESS("Seed complete."))
        self.stdout.write("Demo accounts (email / password):")
        for email, _, _, _, role_name, password in USERS:
            self.stdout.write(f"  {email:25s}  {password:15s} [{role_name}]")

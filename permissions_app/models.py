"""RBAC models.

Three tables form the access-control core:

    Role               — what a user is (admin, manager, user, guest)
    BusinessElement    — what is being protected (users, products, orders, …)
    AccessRoleRule     — for (role, element): which actions are allowed

Action flags are split into "own" and "all":
    read_permission         — can read records they own
    read_all_permission     — can read every record
    create_permission       — can create
    update_permission       — can update records they own
    update_all_permission   — can update any record
    delete_permission       — can delete records they own
    delete_all_permission   — can delete any record

A "record they own" is a record whose `owner_id` matches `request.user.id`
(see business.views for the convention).
"""
from django.db import models


class Role(models.Model):
    name = models.CharField(max_length=64, unique=True)
    description = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "roles"

    def __str__(self) -> str:
        return self.name


class BusinessElement(models.Model):
    """Logical resource (e.g. 'products', 'orders', 'users', 'access_rules')."""

    name = models.CharField(max_length=64, unique=True)
    description = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "business_elements"

    def __str__(self) -> str:
        return self.name


class AccessRoleRule(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="rules")
    element = models.ForeignKey(
        BusinessElement, on_delete=models.CASCADE, related_name="rules"
    )

    read_permission = models.BooleanField(default=False)
    read_all_permission = models.BooleanField(default=False)
    create_permission = models.BooleanField(default=False)
    update_permission = models.BooleanField(default=False)
    update_all_permission = models.BooleanField(default=False)
    delete_permission = models.BooleanField(default=False)
    delete_all_permission = models.BooleanField(default=False)

    class Meta:
        db_table = "access_roles_rules"
        unique_together = ("role", "element")

    def __str__(self) -> str:
        return f"{self.role}->{self.element}"

    PERMISSION_FIELDS = (
        "read_permission",
        "read_all_permission",
        "create_permission",
        "update_permission",
        "update_all_permission",
        "delete_permission",
        "delete_all_permission",
    )

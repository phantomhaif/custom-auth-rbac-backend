from django.urls import path

from . import views

urlpatterns = [
    path("roles", views.roles_list, name="roles_list"),
    path("roles/<int:pk>", views.role_detail, name="role_detail"),
    path("elements", views.elements_list, name="elements_list"),
    path("elements/<int:pk>", views.element_detail, name="element_detail"),
    path("rules", views.rules_list, name="rules_list"),
    path("rules/<int:pk>", views.rule_detail, name="rule_detail"),
]

from django.urls import path

from . import views


urlpatterns = [
    path("products",          views.products_list,   name="products_list"),
    path("products/<int:pk>", views.products_detail, name="products_detail"),
    path("orders",            views.orders_list,     name="orders_list"),
    path("orders/<int:pk>",   views.orders_detail,   name="orders_detail"),
    path("shops",             views.shops_list,      name="shops_list"),
    path("shops/<int:pk>",    views.shops_detail,    name="shops_detail"),
]

from django.urls import path, include


urlpatterns = [
    path("api/auth/", include("accounts.urls")),
    path("api/admin/", include("permissions_app.urls")),
    path("api/", include("business.urls")),
]

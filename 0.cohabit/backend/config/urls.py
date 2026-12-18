"""Root URL configuration."""
from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

from apps.core.frontend import frontend_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.core.urls")),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.profiles.urls")),
    path("api/", include("apps.matching.urls")),
    path("api/", include("apps.rooms.urls")),
    path("api/", include("apps.connections.urls")),
    path("api/", include("apps.notifications.urls")),
    path("api/", include("apps.adminops.urls")),
    path("api/", include("apps.catalog.urls")),
    path(
        "api/schema/",
        SpectacularAPIView.as_view(permission_classes=[AllowAny]),
        name="schema",
    ),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[AllowAny]),
        name="swagger-ui",
    ),
    re_path(
        r"^(?!api(?:/|$)|admin(?:/|$)|static(?:/|$)|media(?:/|$))(?P<path>.*)$",
        frontend_view,
        name="frontend",
    ),
]

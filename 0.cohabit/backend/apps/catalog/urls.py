from django.urls import re_path

from apps.catalog.views import catalog_view

app_name = "catalog"

urlpatterns = [
    re_path(r"^catalog/?$", catalog_view, name="catalog"),
]

from django.db.models import Prefetch
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.catalog.constants import CATALOG_VERSION
from apps.catalog.models import College, Major

_CACHE_CONTROL = "public, max-age=3600"


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def catalog_view(request):
    """公开目录：只返回启用的学院/专业，供注册与设置页选择器使用。"""
    active_majors = Major.objects.filter(is_active=True).order_by("sort_order", "code")
    colleges = (
        College.objects.filter(is_active=True)
        .prefetch_related(Prefetch("majors", queryset=active_majors))
        .order_by("sort_order", "code")
    )
    payload = {
        "version": CATALOG_VERSION,
        "colleges": [
            {
                "code": college.code,
                "name": college.name,
                "label": college.label,
                "majors": [
                    {
                        "code": major.code,
                        "name": major.name,
                        "label": major.label,
                        "college_code": college.code,
                    }
                    for major in college.majors.all()
                ],
            }
            for college in colleges
        ],
    }
    response = Response(payload)
    response["Cache-Control"] = _CACHE_CONTROL
    return response

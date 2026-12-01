"""accounts 测试公共 fixture。"""

from __future__ import annotations

import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _debug_mode(settings):
    """pytest-django 默认把 DEBUG 置 False；这里恢复开发态语义（固定验证码/dev_code）。"""
    settings.DEBUG = True
    return settings


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _catalog():
    """注册/Me 契约依赖目录数据；账号测试统一使用 09/090。"""
    from apps.catalog.models import College, Major

    college = College.objects.create(code="09", name="计算机科学与工程学院", sort_order=9)
    Major.objects.create(code="090", name="计算机科学与技术", college=college, sort_order=1)
    return college

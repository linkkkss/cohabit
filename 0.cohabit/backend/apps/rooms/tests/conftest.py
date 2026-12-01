"""rooms 测试公共 fixture。"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _catalog():
    """广场按 major_code 过滤时会校验专业属于学院；测试目录使用 09/090/711。"""
    from apps.catalog.models import College, Major

    college = College.objects.create(code="09", name="计算机学院", sort_order=1)
    Major.objects.create(code="090", name="计算机科学", college=college, sort_order=1)
    Major.objects.create(code="711", name="软件工程", college=college, sort_order=2)
    return college

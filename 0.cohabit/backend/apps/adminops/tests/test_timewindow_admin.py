"""时间窗后台按目录选择学院：写入名称快照 + college_code。"""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.admin.sites import AdminSite
from django.utils import timezone

from apps.adminops.admin import TimeWindowAdmin, TimeWindowAdminForm
from apps.adminops.models import TimeWindow
from apps.catalog.models import College

pytestmark = pytest.mark.django_db


@pytest.fixture
def colleges():
    return {
        "computer": College.objects.create(
            code="09", name="计算机科学与工程学院", sort_order=9
        ),
        "foreign": College.objects.create(
            code="17", name="外国语学院", sort_order=17
        ),
    }


def form_data(code: str, **overrides):
    start = timezone.now()
    data = {
        "college_code": code,
        "start_at": start.strftime("%Y-%m-%d %H:%M:%S"),
        "end_at": (start + timedelta(hours=2)).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "note": "",
    }
    data.update(overrides)
    return data


def test_timewindow_form_saves_catalog_name_and_code(colleges):
    form = TimeWindowAdminForm(data=form_data("17"))

    assert form.is_valid(), form.errors
    window = form.save()

    assert window.college == "外国语学院"
    assert window.college_code == "17"
    assert TimeWindow.objects.get(pk=window.pk).college_code == "17"


def test_timewindow_form_rejects_unknown_college(colleges):
    form = TimeWindowAdminForm(data=form_data("99"))

    assert not form.is_valid()
    assert "college_code" in form.errors


def test_timewindow_admin_exposes_college_code(colleges):
    model_admin = TimeWindowAdmin(TimeWindow, AdminSite())

    assert "college_code" in model_admin.list_display
    assert "college_code" in model_admin.search_fields
    assert model_admin.form is TimeWindowAdminForm

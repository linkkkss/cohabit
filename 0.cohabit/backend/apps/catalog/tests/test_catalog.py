import json
from io import StringIO
from pathlib import Path

import pytest
from django.contrib import admin
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.admin import CollegeAdmin, MajorAdmin
from apps.catalog.constants import CATALOG_VERSION
from apps.catalog.models import College, Major
from apps.catalog.services import (
    CatalogEntry,
    CatalogImportError,
    default_fixture_path,
    entries_from_json,
    entries_from_xlsx,
    import_catalog_file,
    import_entries,
    load_entries,
)

pytestmark = pytest.mark.django_db

REPO_ROOT = Path(__file__).resolve().parents[5]
SOURCE_XLSX = REPO_ROOT / "院系与专业信息表.xlsx"


@pytest.fixture
def catalog_file() -> Path:
    return default_fixture_path()


@pytest.fixture
def imported_catalog(catalog_file):
    import_catalog_file(catalog_file)


def test_fixture_has_31_colleges_and_138_majors(catalog_file):
    payload = json.loads(catalog_file.read_text(encoding="utf-8"))
    assert payload["version"] == CATALOG_VERSION
    assert len(payload["colleges"]) == 31
    assert sum(len(college["majors"]) for college in payload["colleges"]) == 138

    entries = load_entries(catalog_file)
    assert len(entries) == 138
    assert len({entry.college_code for entry in entries}) == 31
    assert len({entry.major_code for entry in entries}) == 138


@pytest.mark.skipif(not SOURCE_XLSX.is_file(), reason="源 xlsx 不在仓库根目录")
def test_fixture_matches_source_xlsx(catalog_file):
    fixture_entries = entries_from_json(catalog_file)
    source_entries = entries_from_xlsx(SOURCE_XLSX)
    assert len(source_entries) == 138
    assert set(fixture_entries) == set(source_entries)


def test_import_creates_catalog_with_correct_ownership(imported_catalog):
    assert College.objects.count() == 31
    assert Major.objects.count() == 138

    assert Major.objects.get(code="016").college.code == "01"
    assert Major.objects.get(code="191").college.code == "19"
    assert Major.objects.get(code="753").college.code == "75"

    expected = {
        (entry.college_code, entry.major_code) for entry in load_entries(default_fixture_path())
    }
    actual = {
        (major.college.code, major.code)
        for major in Major.objects.select_related("college")
    }
    assert actual == expected


def test_import_is_idempotent(imported_catalog, catalog_file):
    summary = import_catalog_file(catalog_file)
    assert summary.colleges_created == 0
    assert summary.colleges_updated == 0
    assert summary.colleges_deactivated == 0
    assert summary.majors_created == 0
    assert summary.majors_updated == 0
    assert summary.majors_deactivated == 0
    assert summary.total_colleges == 31
    assert summary.total_majors == 138
    assert College.objects.count() == 31
    assert Major.objects.count() == 138


def test_dry_run_writes_nothing(catalog_file):
    summary = import_catalog_file(catalog_file, dry_run=True)
    assert summary.dry_run is True
    assert summary.colleges_created == 31
    assert summary.majors_created == 138
    assert summary.total_colleges == 31
    assert summary.total_majors == 138
    assert College.objects.count() == 0
    assert Major.objects.count() == 0


def test_missing_entries_are_deactivated_not_deleted(imported_catalog, catalog_file):
    summary = import_entries(
        [CatalogEntry("01", "建筑学院", "016", "城乡规划", 1, 1)]
    )
    assert summary.majors_deactivated == 137
    assert summary.colleges_deactivated == 30
    assert Major.objects.filter(is_active=True).count() == 1
    assert College.objects.filter(is_active=True).count() == 1
    # 旧数据保留，只停用
    assert Major.objects.count() == 138
    assert College.objects.count() == 31

    restored = import_catalog_file(catalog_file)
    assert restored.colleges_updated == 30
    assert restored.majors_updated == 137
    assert College.objects.filter(is_active=True).count() == 31
    assert Major.objects.filter(is_active=True).count() == 138


def test_duplicate_major_code_rejected():
    entries = [
        CatalogEntry("01", "建筑学院", "011", "建筑学", 1, 1),
        CatalogEntry("19", "化学化工学院", "011", "化学工程与工艺", 2, 2),
    ]
    with pytest.raises(CatalogImportError, match="专业代码重复"):
        import_entries(entries)


def test_college_code_with_two_names_rejected():
    entries = [
        CatalogEntry("01", "建筑学院", "011", "建筑学", 1, 1),
        CatalogEntry("01", "土木工程学院", "012", "土木工程", 2, 1),
    ]
    with pytest.raises(CatalogImportError, match="多个名称"):
        import_entries(entries)


def test_duplicate_major_name_in_same_college_rejected():
    entries = [
        CatalogEntry("01", "建筑学院", "011", "建筑学", 1, 1),
        CatalogEntry("01", "建筑学院", "999", "建筑学", 2, 1),
    ]
    with pytest.raises(CatalogImportError, match="专业名称重复"):
        import_entries(entries)


def test_college_code_is_unique_at_database_level():
    College.objects.create(code="01", name="建筑学院")
    with pytest.raises(IntegrityError), transaction.atomic():
        College.objects.create(code="01", name="建筑学院（重复）")


def test_major_code_is_globally_unique():
    college_a = College.objects.create(code="01", name="建筑学院")
    college_b = College.objects.create(code="19", name="化学化工学院")
    Major.objects.create(code="011", name="建筑学", college=college_a)
    with pytest.raises(IntegrityError), transaction.atomic():
        Major.objects.create(code="011", name="化学工程与工艺", college=college_b)


def test_catalog_api_returns_nested_active_items(imported_catalog):
    College.objects.filter(code="61").update(is_active=False)
    Major.objects.filter(code="011").update(is_active=False)

    response = APIClient().get("/api/catalog")
    assert response.status_code == 200
    assert response["Cache-Control"] == "public, max-age=3600"

    payload = response.json()
    assert payload["version"] == CATALOG_VERSION
    assert len(payload["colleges"]) == 30
    college_codes = {college["code"] for college in payload["colleges"]}
    assert "01" in college_codes
    assert "61" not in college_codes

    college_01 = next(
        college for college in payload["colleges"] if college["code"] == "01"
    )
    assert college_01["name"] == "建筑学院"
    assert college_01["label"] == "01-建筑学院"
    major_codes = {major["code"] for major in college_01["majors"]}
    assert major_codes == {"016"}
    major = college_01["majors"][0]
    assert major["name"] == "城乡规划"
    assert major["label"] == "016-城乡规划"
    assert major["college_code"] == "01"

    assert sum(len(college["majors"]) for college in payload["colleges"]) == 138 - 33 - 1


def test_catalog_api_trailing_slash_optional(imported_catalog):
    client = APIClient()
    assert client.get("/api/catalog/").status_code == 200
    assert client.get("/api/catalog").status_code == 200


def test_admin_registers_catalog_models():
    assert admin.site.is_registered(College)
    assert admin.site.is_registered(Major)
    assert isinstance(admin.site._registry[College], CollegeAdmin)
    assert isinstance(admin.site._registry[Major], MajorAdmin)
    assert admin.site._registry[College].has_delete_permission(None) is False
    assert admin.site._registry[Major].has_delete_permission(None) is False


def test_admin_changelist_available_for_staff(client, imported_catalog):
    admin_user = User.objects.create_superuser(
        email="catalog-admin@example.com",
        password="CatalogPass123!",
        nickname="目录管理员",
        gender="MALE",
        college="建筑学院",
    )
    assert client.login(email=admin_user.email, password="CatalogPass123!")

    for model_name in ("college", "major"):
        response = client.get(f"/admin/catalog/{model_name}/")
        assert response.status_code == 200, model_name


def test_import_catalog_command_default(catalog_file):
    out = StringIO()
    call_command("import_catalog", stdout=out)
    text = out.getvalue()
    assert "共 31" in text
    assert "共 138" in text
    assert College.objects.count() == 31
    assert Major.objects.count() == 138


def test_import_catalog_command_dry_run(catalog_file):
    out = StringIO()
    call_command("import_catalog", "--dry-run", stdout=out)
    text = out.getvalue()
    assert "dry-run" in text
    assert "共 31" in text
    assert "共 138" in text
    assert College.objects.count() == 0
    assert Major.objects.count() == 0


def test_import_catalog_command_rejects_missing_file(tmp_path):
    with pytest.raises(CommandError, match="目录文件不存在"):
        call_command("import_catalog", "--file", str(tmp_path / "nope.json"), stdout=StringIO())


@pytest.mark.skipif(not SOURCE_XLSX.is_file(), reason="源 xlsx 不在仓库根目录")
def test_import_catalog_command_from_xlsx():
    out = StringIO()
    call_command("import_catalog", "--file", str(SOURCE_XLSX), stdout=out)
    assert "共 31" in out.getvalue()
    assert "共 138" in out.getvalue()
    assert College.objects.count() == 31
    assert Major.objects.count() == 138

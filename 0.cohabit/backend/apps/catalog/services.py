"""院系/专业目录导入服务。

数据来源：
- fixtures/catalog_2026.json（默认，随代码发布）
- 《院系与专业信息表.xlsx》（重导入时使用，纯标准库解析）

导入语义：按 code 幂等 upsert；源文件中不存在的旧条目只停用（is_active=False），
不物理删除，避免破坏历史 User/Room 上的名称快照。
"""

from __future__ import annotations

import json
from collections import OrderedDict
from dataclasses import asdict, dataclass
from pathlib import Path

from django.db import transaction

from apps.catalog.constants import DEFAULT_FIXTURE
from apps.catalog.models import College, Major
from apps.catalog.xlsx import XlsxError, read_rows

XLSX_REQUIRED_COLUMNS = ("院系代码", "院系名称", "专业代码", "专业名称")


class CatalogImportError(ValueError):
    """目录文件格式错误或数据校验失败。"""


@dataclass(frozen=True)
class CatalogEntry:
    """一行目录数据：一个专业及其所属学院。"""

    college_code: str
    college_name: str
    major_code: str
    major_name: str
    sort_order: int
    college_sort_order: int


@dataclass
class ImportSummary:
    """导入结果计数（dry-run 时表示“将会”发生的变化）。"""

    entries: int = 0
    colleges_created: int = 0
    colleges_updated: int = 0
    colleges_deactivated: int = 0
    majors_created: int = 0
    majors_updated: int = 0
    majors_deactivated: int = 0
    total_colleges: int = 0
    total_majors: int = 0
    dry_run: bool = False

    def as_dict(self) -> dict[str, int | bool]:
        return asdict(self)


def default_fixture_path() -> Path:
    return Path(__file__).resolve().parent / DEFAULT_FIXTURE


def load_entries(path: str | Path | None = None) -> list[CatalogEntry]:
    """按扩展名读取目录文件；path 为空时读取默认 fixture。"""
    target = Path(path) if path else default_fixture_path()
    if not target.is_file():
        raise CatalogImportError(f"目录文件不存在：{target}")
    suffix = target.suffix.lower()
    if suffix == ".json":
        return entries_from_json(target)
    if suffix in {".xlsx", ".xlsm"}:
        return entries_from_xlsx(target)
    raise CatalogImportError(
        f"不支持的目录文件类型：{target.suffix or '(无扩展名)'}（仅支持 .json/.xlsx）"
    )


def entries_from_json(path: str | Path) -> list[CatalogEntry]:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise CatalogImportError(f"无法读取目录 JSON：{path}（{exc}）") from exc
    except json.JSONDecodeError as exc:
        raise CatalogImportError(f"目录 JSON 解析失败：{exc}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("colleges"), list):
        raise CatalogImportError("目录 JSON 需为对象，且包含 colleges 数组")

    entries: list[CatalogEntry] = []
    major_sequence = 0
    for college_index, college in enumerate(payload["colleges"], start=1):
        if not isinstance(college, dict):
            raise CatalogImportError(f"colleges 第 {college_index} 项需为对象")
        college_code = _text(college.get("code"))
        college_name = _text(college.get("name"))
        if not college_code or not college_name:
            raise CatalogImportError(f"colleges 第 {college_index} 项缺少 code/name")
        college_sort_order = _integer(
            college.get("sort_order"), college_index, f"学院 {college_code} 的 sort_order"
        )
        majors = college.get("majors") or []
        if not isinstance(majors, list):
            raise CatalogImportError(f"学院 {college_code} 的 majors 需为数组")
        for major in majors:
            if not isinstance(major, dict):
                raise CatalogImportError(f"学院 {college_code} 的 majors 项需为对象")
            major_sequence += 1
            major_code = _text(major.get("code"))
            major_name = _text(major.get("name"))
            if not major_code or not major_name:
                raise CatalogImportError(
                    f"学院 {college_code} 有专业缺少 code/name（第 {major_sequence} 个专业）"
                )
            sort_order = _integer(
                major.get("sort_order"),
                major_sequence,
                f"专业 {major_code} 的 sort_order",
            )
            entries.append(
                CatalogEntry(
                    college_code=college_code,
                    college_name=college_name,
                    major_code=major_code,
                    major_name=major_name,
                    sort_order=sort_order,
                    college_sort_order=college_sort_order,
                )
            )
    return entries


def entries_from_xlsx(path: str | Path) -> list[CatalogEntry]:
    try:
        rows = read_rows(path)
    except XlsxError as exc:
        raise CatalogImportError(str(exc)) from exc

    header_index = None
    for index, row in enumerate(rows):
        if all(column in row for column in XLSX_REQUIRED_COLUMNS):
            header_index = index
            break
    if header_index is None:
        raise CatalogImportError(
            "xlsx 缺少表头：院系代码/院系名称/专业代码/专业名称"
        )

    header = [cell.strip() for cell in rows[header_index]]
    positions = {column: header.index(column) for column in XLSX_REQUIRED_COLUMNS}
    sequence_position = header.index("序号") if "序号" in header else None

    def cell(row: list[str], column: str) -> str:
        position = positions[column]
        return row[position].strip() if position < len(row) else ""

    college_sort_orders: "OrderedDict[str, int]" = OrderedDict()
    entries: list[CatalogEntry] = []
    sequence = 0
    for row in rows[header_index + 1 :]:
        college_code = cell(row, "院系代码")
        college_name = cell(row, "院系名称")
        major_code = cell(row, "专业代码")
        major_name = cell(row, "专业名称")
        if not any((college_code, college_name, major_code, major_name)):
            continue
        sequence += 1
        if not college_code or not college_name or not major_code or not major_name:
            raise CatalogImportError(
                f"xlsx 第 {header_index + 1 + sequence} 行缺少院系/专业代码或名称"
            )
        if college_code not in college_sort_orders:
            college_sort_orders[college_code] = len(college_sort_orders) + 1
        sort_order = sequence
        if sequence_position is not None and sequence_position < len(row):
            raw_sequence = row[sequence_position].strip()
            if raw_sequence:
                sort_order = _integer(raw_sequence, sequence, "序号")
        entries.append(
            CatalogEntry(
                college_code=college_code,
                college_name=college_name,
                major_code=major_code,
                major_name=major_name,
                sort_order=sort_order,
                college_sort_order=college_sort_orders[college_code],
            )
        )
    return entries


def validate_entries(entries: list[CatalogEntry]) -> list[CatalogEntry]:
    """校验导入数据并返回去除首尾空白的副本；发现重复 code 或缺失字段时整批拒绝。"""
    if not entries:
        raise CatalogImportError("目录数据为空")

    college_code_limit = College._meta.get_field("code").max_length
    college_name_limit = College._meta.get_field("name").max_length
    major_code_limit = Major._meta.get_field("code").max_length
    major_name_limit = Major._meta.get_field("name").max_length

    college_meta: dict[str, tuple[str, int]] = {}
    seen_majors: dict[str, int] = {}
    seen_college_major_names: dict[tuple[str, str], int] = {}
    normalized: list[CatalogEntry] = []
    for index, entry in enumerate(entries, start=1):
        college_code = entry.college_code.strip()
        college_name = entry.college_name.strip()
        major_code = entry.major_code.strip()
        major_name = entry.major_name.strip()
        if not all((college_code, college_name, major_code, major_name)):
            raise CatalogImportError(f"第 {index} 条目录记录缺少 code 或 name")
        _check_length(index, "学院代码", college_code, college_code_limit)
        _check_length(index, "学院名称", college_name, college_name_limit)
        _check_length(index, "专业代码", major_code, major_code_limit)
        _check_length(index, "专业名称", major_name, major_name_limit)

        previous_meta = college_meta.get(college_code)
        if previous_meta is None:
            college_meta[college_code] = (college_name, entry.college_sort_order)
        else:
            previous_name, previous_sort = previous_meta
            if previous_name != college_name:
                raise CatalogImportError(
                    f"学院代码 {college_code} 对应多个名称：{previous_name} / {college_name}"
                )
            if previous_sort != entry.college_sort_order:
                raise CatalogImportError(
                    f"学院 {college_code} 的 sort_order 不一致："
                    f"{previous_sort} / {entry.college_sort_order}"
                )
        if major_code in seen_majors:
            raise CatalogImportError(
                f"专业代码重复：{major_code}（第 {seen_majors[major_code]} 与第 {index} 条）"
            )
        seen_majors[major_code] = index
        name_key = (college_code, major_name)
        if name_key in seen_college_major_names:
            raise CatalogImportError(
                f"学院 {college_code} 下专业名称重复：{major_name}"
                f"（第 {seen_college_major_names[name_key]} 与第 {index} 条）"
            )
        seen_college_major_names[name_key] = index
        normalized.append(
            CatalogEntry(
                college_code=college_code,
                college_name=college_name,
                major_code=major_code,
                major_name=major_name,
                sort_order=entry.sort_order,
                college_sort_order=entry.college_sort_order,
            )
        )
    return normalized


def import_entries(
    entries: list[CatalogEntry], *, dry_run: bool = False
) -> ImportSummary:
    """幂等导入目录条目，返回新增/更新/停用计数。"""
    records = validate_entries(list(entries))

    colleges_in: "OrderedDict[str, CatalogEntry]" = OrderedDict()
    major_by_code: "OrderedDict[str, CatalogEntry]" = OrderedDict()
    for entry in records:
        colleges_in.setdefault(entry.college_code, entry)
        major_by_code.setdefault(entry.major_code, entry)

    existing_colleges = {college.code: college for college in College.objects.all()}
    existing_majors = {
        major.code: major for major in Major.objects.select_related("college")
    }
    summary = ImportSummary(
        entries=len(records),
        total_colleges=len(existing_colleges)
        + sum(1 for code in colleges_in if code not in existing_colleges),
        total_majors=len(existing_majors)
        + sum(1 for code in major_by_code if code not in existing_majors),
        dry_run=dry_run,
    )

    with transaction.atomic():
        resolved_colleges: dict[str, College] = {}
        for code, entry in colleges_in.items():
            college = existing_colleges.get(code)
            if college is None:
                summary.colleges_created += 1
                if not dry_run:
                    college = College.objects.create(
                        code=code,
                        name=entry.college_name,
                        sort_order=entry.college_sort_order,
                        is_active=True,
                    )
            else:
                if (
                    college.name != entry.college_name
                    or college.sort_order != entry.college_sort_order
                    or not college.is_active
                ):
                    summary.colleges_updated += 1
                    if not dry_run:
                        college.name = entry.college_name
                        college.sort_order = entry.college_sort_order
                        college.is_active = True
                        college.save(
                            update_fields=[
                                "name",
                                "sort_order",
                                "is_active",
                                "updated_at",
                            ]
                        )
            if college is not None:
                resolved_colleges[code] = college

        for entry in major_by_code.values():
            major = existing_majors.get(entry.major_code)
            if major is None:
                summary.majors_created += 1
                if not dry_run:
                    Major.objects.create(
                        code=entry.major_code,
                        name=entry.major_name,
                        college=resolved_colleges[entry.college_code],
                        sort_order=entry.sort_order,
                        is_active=True,
                    )
                continue
            changed = (
                major.name != entry.major_name
                or major.sort_order != entry.sort_order
                or major.college.code != entry.college_code
                or not major.is_active
            )
            if not changed:
                continue
            summary.majors_updated += 1
            if not dry_run:
                major.name = entry.major_name
                major.college = resolved_colleges[entry.college_code]
                major.sort_order = entry.sort_order
                major.is_active = True
                major.save(
                    update_fields=[
                        "name",
                        "college",
                        "sort_order",
                        "is_active",
                        "updated_at",
                    ]
                )

        for code, major in existing_majors.items():
            if code not in major_by_code and major.is_active:
                summary.majors_deactivated += 1
                if not dry_run:
                    major.is_active = False
                    major.save(update_fields=["is_active", "updated_at"])

        for code, college in existing_colleges.items():
            if code not in colleges_in and college.is_active:
                summary.colleges_deactivated += 1
                if not dry_run:
                    college.is_active = False
                    college.save(update_fields=["is_active", "updated_at"])

    return summary


def import_catalog_file(
    path: str | Path | None = None, *, dry_run: bool = False
) -> ImportSummary:
    """读取目录文件并导入；path 为空时读取默认 fixture。"""
    return import_entries(load_entries(path), dry_run=dry_run)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _integer(value: object, default: int, label: str) -> int:
    if value is None or value == "":
        return default
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise CatalogImportError(f"{label} 需为整数：{value!r}") from exc
    if number < 0:
        raise CatalogImportError(f"{label} 不能为负数：{number}")
    return number


def _check_length(index: int, label: str, value: str, limit: int) -> None:
    if len(value) > limit:
        raise CatalogImportError(f"第 {index} 条{label}超过 {limit} 字符：{value}")

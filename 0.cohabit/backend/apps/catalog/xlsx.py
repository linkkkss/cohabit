"""纯标准库读取 .xlsx 文件（不依赖 openpyxl），只解析第一个工作表的单元格文本。

用途：把《院系与专业信息表.xlsx》导入为目录数据。支持共享字符串、内联字符串、
布尔值与数字单元格；公式只取缓存值。遇到损坏或不支持的容器时抛出 XlsxError。
"""

from __future__ import annotations

import posixpath
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

_SML = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS = {"m": _SML}
_CELL_REF_RE = re.compile(r"^([A-Z]+)")


class XlsxError(ValueError):
    """xlsx 文件无法读取或格式不受支持。"""


def read_rows(path: str | Path) -> list[list[str]]:
    """读取第一个工作表，返回按行组织的字符串单元格列表（保留空行）。"""
    try:
        with zipfile.ZipFile(path) as archive:
            shared = _read_shared_strings(archive)
            sheet_name = _first_sheet_name(archive)
            try:
                sheet_xml = archive.read(sheet_name)
            except KeyError as exc:
                raise XlsxError(f"xlsx 缺少工作表文件：{sheet_name}") from exc
    except zipfile.BadZipFile as exc:
        raise XlsxError(f"不是有效的 xlsx 文件：{path}") from exc
    except OSError as exc:
        raise XlsxError(f"无法读取 xlsx 文件：{path}（{exc}）") from exc

    try:
        root = ET.fromstring(sheet_xml)
    except ET.ParseError as exc:
        raise XlsxError(f"工作表 XML 解析失败：{exc}") from exc

    rows: list[list[str]] = []
    sheet_data = root.find("m:sheetData", _NS)
    if sheet_data is None:
        return rows
    for row_element in sheet_data.findall("m:row", _NS):
        values: list[str] = []
        for cell in row_element.findall("m:c", _NS):
            reference = cell.get("r") or ""
            match = _CELL_REF_RE.match(reference)
            if match:
                column = _column_index(match.group(1))
                while len(values) <= column:
                    values.append("")
                values[column] = _cell_text(cell, shared)
            else:
                values.append(_cell_text(cell, shared))
        rows.append([value.strip() for value in values])
    return rows


def _read_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    try:
        payload = archive.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise XlsxError(f"共享字符串解析失败：{exc}") from exc
    return [value for value in (_rich_text(si) for si in root.findall("m:si", _NS))]


def _rich_text(element: ET.Element) -> str:
    return "".join(node.text or "" for node in element.iter(f"{{{_SML}}}t"))


def _first_sheet_name(archive: zipfile.ZipFile) -> str:
    names = set(archive.namelist())
    relationship_id = None
    if "xl/workbook.xml" in names:
        try:
            workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        except ET.ParseError as exc:
            raise XlsxError(f"workbook.xml 解析失败：{exc}") from exc
        sheet = workbook.find("m:sheets/m:sheet", _NS)
        if sheet is not None:
            relationship_id = sheet.get(f"{{{_REL}}}id")

    if relationship_id and "xl/_rels/workbook.xml.rels" in names:
        try:
            relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        except ET.ParseError as exc:
            raise XlsxError(f"workbook.xml.rels 解析失败：{exc}") from exc
        for relationship in relationships:
            if relationship.get("Id") != relationship_id:
                continue
            target = relationship.get("Target") or ""
            if target.startswith("/"):
                return target.lstrip("/")
            resolved = posixpath.normpath(posixpath.join("xl", target))
            if resolved in names:
                return resolved

    candidates = sorted(
        name
        for name in names
        if name.startswith("xl/worksheets/") and name.endswith(".xml")
    )
    if not candidates:
        raise XlsxError("xlsx 中没有工作表")
    return candidates[0]


def _cell_text(cell: ET.Element, shared_strings: list[str]) -> str:
    cell_type = cell.get("t")
    if cell_type == "inlineStr":
        inline = cell.find("m:is", _NS)
        return _rich_text(inline) if inline is not None else ""
    value = cell.find("m:v", _NS)
    text = value.text if value is not None and value.text is not None else ""
    if cell_type == "s":
        try:
            return shared_strings[int(text)]
        except (ValueError, IndexError) as exc:
            raise XlsxError(f"共享字符串索引无效：{text!r}") from exc
    if cell_type == "b":
        return "TRUE" if text == "1" else "FALSE"
    return text


def _column_index(letters: str) -> int:
    index = 0
    for letter in letters:
        index = index * 26 + (ord(letter) - ord("A") + 1)
    return index - 1

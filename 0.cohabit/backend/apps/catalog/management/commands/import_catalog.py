from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.constants import CATALOG_VERSION
from apps.catalog.services import (
    CatalogImportError,
    default_fixture_path,
    import_catalog_file,
)


class Command(BaseCommand):
    help = (
        "幂等导入院系/专业目录；默认读取 apps/catalog/fixtures/catalog_2026.json，"
        "也可用 --file 指定 .json 或 .xlsx。"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            dest="file",
            default=None,
            help="目录文件路径（.json/.xlsx）；缺省使用内置 catalog_2026.json",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="只校验并打印将发生的变化，不写数据库",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        path = Path(options["file"]) if options["file"] else default_fixture_path()
        try:
            summary = import_catalog_file(path, dry_run=dry_run)
        except CatalogImportError as exc:
            raise CommandError(str(exc)) from exc

        prefix = "[dry-run] " if dry_run else ""
        self.stdout.write(f"{prefix}目录文件：{path}（版本 {CATALOG_VERSION}）")
        self.stdout.write(
            f"{prefix}学院：新增 {summary.colleges_created}，"
            f"更新 {summary.colleges_updated}，停用 {summary.colleges_deactivated}，"
            f"共 {summary.total_colleges}"
        )
        self.stdout.write(
            f"{prefix}专业：新增 {summary.majors_created}，"
            f"更新 {summary.majors_updated}，停用 {summary.majors_deactivated}，"
            f"共 {summary.total_majors}"
        )
        if dry_run:
            self.stdout.write(self.style.WARNING("dry-run：未写入数据库"))
        else:
            self.stdout.write(self.style.SUCCESS("目录导入完成"))

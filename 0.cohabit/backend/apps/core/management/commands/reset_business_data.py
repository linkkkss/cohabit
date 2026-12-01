"""``reset_business_data``：一次性清空业务数据（2026 级上线重置，v3 §5）。

破坏性操作：删除全部业务数据与 User（含管理员），只保留 catalog 与迁移记录。
执行前必须确认当前库是演示库；本命令不会自动备份。
"""

from __future__ import annotations

import os

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import GRADE_2026, ContactInfo, InviteCode, User
from apps.adminops.models import AuditLog, Block, Report, TimeWindow
from apps.connections.models import ConnectionRequest
from apps.notifications.models import Notification
from apps.profiles.models import Profile
from apps.rooms.models import Room, RoomMember, RoomTransfer

CONFIRMATION = "RESET"
DEFAULT_ADMIN_EMAIL = "admin@cohabit.local"
ADMIN_PASSWORD_ENV = "COHABIT_ADMIN_PASSWORD"

# 按依赖顺序删除；Room.owner / RoomTransfer 的 from_owner/to_member 是 PROTECT，
# 因此必须先清空子表与 Room，再删 User。
RESET_MODELS = (
    ("notifications.Notification", Notification),
    ("connections.ConnectionRequest", ConnectionRequest),
    ("rooms.RoomTransfer", RoomTransfer),
    ("rooms.RoomMember", RoomMember),
    ("rooms.Room", Room),
    ("adminops.Report", Report),
    ("adminops.Block", Block),
    ("profiles.Profile", Profile),
    ("accounts.ContactInfo", ContactInfo),
    ("adminops.TimeWindow", TimeWindow),
    ("adminops.AuditLog", AuditLog),
    ("accounts.InviteCode", InviteCode),
)


class Command(BaseCommand):
    help = (
        "危险：清空全部业务数据与用户（含管理员），保留 catalog、Django 迁移记录与权限表。"
        "用于 2026 级上线前的一次性重置。"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="跳过交互确认（仅用于自动化/测试；本地演示库请手动输入确认）",
        )
        parser.add_argument(
            "--admin-email",
            default="",
            help=(
                "重置后重建的管理员邮箱；留空则只清空、不重建。"
                f"示例：{DEFAULT_ADMIN_EMAIL}"
            ),
        )
        parser.add_argument(
            "--admin-password",
            default="",
            help=(
                "重建管理员密码；不传则读取环境变量 "
                f"{ADMIN_PASSWORD_ENV}。"
            ),
        )
        parser.add_argument(
            "--admin-nickname",
            default="系统管理员",
            help="重建管理员的昵称（默认：系统管理员）",
        )

    def handle(self, *args, **options):
        verbosity = int(options.get("verbosity", 1))
        if not options["force"]:
            self.stdout.write(
                self.style.WARNING(
                    "即将删除全部业务数据与用户（含管理员），只保留 catalog 与迁移记录。"
                    "此操作不可逆！"
                )
            )
            answer = input(f"确认请输入 {CONFIRMATION}（其他任意输入取消）：").strip()
            if answer != CONFIRMATION:
                raise CommandError("已取消：未执行 reset_business_data。")

        admin_email = (options["admin_email"] or "").strip().lower()
        admin_password = options["admin_password"] or os.environ.get(
            ADMIN_PASSWORD_ENV, ""
        )
        if admin_email and not admin_password:
            raise CommandError(
                "已指定 --admin-email 但未提供密码：请传 --admin-password，"
                f"或设置环境变量 {ADMIN_PASSWORD_ENV}。"
            )

        deleted: list[tuple[str, int]] = []
        with transaction.atomic():
            for label, model in RESET_MODELS:
                count = model.objects.count()
                if count:
                    model.objects.all().delete()
                deleted.append((label, count))

            user_count = User.objects.count()
            if user_count:
                User.objects.all().delete()

            if admin_email:
                User.objects.create_superuser(
                    email=admin_email,
                    password=admin_password,
                    nickname=options["admin_nickname"] or "系统管理员",
                    gender=User.Gender.MALE,
                    grade=GRADE_2026,
                    college="",
                )

        if verbosity:
            for label, count in deleted:
                self.stdout.write(f"  {label}: {count}")
            self.stdout.write(f"  accounts.User: {user_count}")

        if admin_email:
            if verbosity:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"reset_business_data 完成；已重建管理员 {admin_email}。"
                    )
                )
        elif verbosity:
            self.stdout.write(
                self.style.SUCCESS(
                    "reset_business_data 完成；未重建管理员，请用 "
                    "--admin-email/--admin-password 或 createsuperuser 重建后再进 Admin。"
                )
            )

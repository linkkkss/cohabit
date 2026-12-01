"""``reset_business_data`` 命令测试：清空业务数据、保留 catalog、重建管理员。"""

from __future__ import annotations

import io
from datetime import timedelta

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.accounts.models import ContactInfo, InviteCode, User
from apps.adminops.models import AuditLog, Block, Report, TimeWindow
from apps.catalog.models import College, Major
from apps.connections.models import ConnectionRequest
from apps.notifications.models import Notification
from apps.profiles.models import Profile
from apps.rooms.models import Room, RoomMember, RoomTransfer

pytestmark = pytest.mark.django_db


def make_user(email: str = "u1@stu.edu.cn", *, admin: bool = False) -> User:
    if admin:
        return User.objects.create_superuser(
            email=email,
            password="AdminPass123!",
            nickname="管理员",
            gender=User.Gender.MALE,
            grade=2026,
            college="",
        )
    return User.objects.create_user(
        email=email,
        password="Pass1234!",
        nickname="小满",
        gender=User.Gender.FEMALE,
        grade=2026,
        college="计算机学院",
        college_code="09",
        major="软件工程",
        major_code="711",
    )


def seed_business_rows() -> tuple[User, User, Room]:
    college = College.objects.create(code="09", name="计算机学院", sort_order=1)
    Major.objects.create(code="711", name="软件工程", college=college, sort_order=1)
    owner = make_user("owner@stu.edu.cn")
    target = make_user("target@stu.edu.cn")
    now = timezone.now()

    Notification.objects.create(
        user=owner,
        type=Notification.Type.SYSTEM,
        title="测试通知",
    )
    room = Room.objects.create(
        code="100000001",
        owner=owner,
        capacity=Room.Capacity.TWO,
        member_count=2,
        gender=Room.Gender.FEMALE,
        college=owner.college,
        college_code=owner.college_code,
        major=owner.major,
        major_code=owner.major_code,
        status=Room.Status.RECRUITING,
    )
    RoomMember.objects.create(
        room=room,
        user=owner,
        role=RoomMember.Role.OWNER,
        status=RoomMember.Status.ACTIVE,
    )
    ConnectionRequest.objects.create(
        type=ConnectionRequest.Type.INVITE,
        initiator=owner,
        target=target,
        capacity_pref=2,
        status=ConnectionRequest.Status.PENDING,
        expires_at=now + timedelta(days=1),
    )
    RoomTransfer.objects.create(
        room=room,
        from_owner=owner,
        to_member=target,
        status=RoomTransfer.Status.PENDING,
        expires_at=now + timedelta(days=1),
    )
    Report.objects.create(
        reporter=owner,
        target_type=Report.TargetType.USER,
        target_id=target.id,
        reason="测试举报",
    )
    Block.objects.create(blocker=owner, blocked=target)
    Profile.objects.update_or_create(user=owner, defaults={"completeness": 0})
    ContactInfo.objects.update_or_create(user=owner, defaults={"qq": "10000000"})
    TimeWindow.objects.create(
        college=owner.college,
        college_code=owner.college_code,
        start_at=now,
        end_at=now + timedelta(days=1),
    )
    AuditLog.objects.create(
        actor=owner,
        action="test.action",
        target_type=AuditLog.TargetType.USER,
        target_id=owner.id,
    )
    InviteCode.objects.create(code="COHAB2026", created_by=owner)
    return owner, target, room


def test_reset_clears_business_data_and_keeps_catalog():
    seed_business_rows()
    assert User.objects.count() == 2

    call_command(
        "reset_business_data",
        "--force",
        "--admin-email",
        "admin@cohabit.local",
        "--admin-password",
        "AdminPass123!",
        stdout=io.StringIO(),
    )

    # 业务表全部清空。
    assert Notification.objects.count() == 0
    assert ConnectionRequest.objects.count() == 0
    assert RoomTransfer.objects.count() == 0
    assert RoomMember.objects.count() == 0
    assert Room.objects.count() == 0
    assert Report.objects.count() == 0
    assert Block.objects.count() == 0
    assert TimeWindow.objects.count() == 0
    assert AuditLog.objects.count() == 0
    assert InviteCode.objects.count() == 0

    # 只保留重建的管理员；catalog 与迁移记录不受影响。
    assert User.objects.count() == 1
    admin = User.objects.get()
    # 管理员创建时 profiles.signals 会补空画像/空联系方式壳，仅属于该管理员。
    assert list(Profile.objects.values_list("user_id", flat=True)) == [admin.id]
    assert list(ContactInfo.objects.values_list("user_id", flat=True)) == [admin.id]
    assert admin.email == "admin@cohabit.local"
    assert admin.role == User.Role.ADMIN
    assert admin.is_staff is True and admin.is_superuser is True
    assert admin.is_active is True
    assert admin.check_password("AdminPass123!") is True
    assert admin.college_code == "" and admin.major_code == ""
    assert admin.grade == 2026
    assert College.objects.filter(code="09").exists()
    assert Major.objects.filter(code="711").exists()


def test_reset_without_admin_argument_leaves_no_users():
    seed_business_rows()

    call_command("reset_business_data", "--force", stdout=io.StringIO())

    assert User.objects.count() == 0
    assert College.objects.count() == 1


def test_reset_requires_explicit_confirmation(monkeypatch):
    seed_business_rows()
    monkeypatch.setattr("builtins.input", lambda _prompt: "no")

    with pytest.raises(CommandError):
        call_command("reset_business_data", stdout=io.StringIO())

    assert User.objects.count() == 2


def test_reset_accepts_interactive_confirmation(monkeypatch):
    seed_business_rows()
    monkeypatch.setattr("builtins.input", lambda _prompt: "RESET")

    call_command("reset_business_data", stdout=io.StringIO())

    assert User.objects.count() == 0

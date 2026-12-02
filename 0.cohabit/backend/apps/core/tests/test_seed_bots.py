"""``seed_bots`` 管理命令测试：数据形态、幂等、过滤、重置与画像完整度。"""

from __future__ import annotations

import io

import pytest
from django.core.management import CommandError, call_command

from apps.accounts.models import ContactInfo, User
from apps.catalog.models import College, Major
from apps.core.bots.generator import GENDERS, ambiguous_major_codes, bot_email, bot_uid
from apps.profiles.constants import QUESTIONNAIRE_VERSION
from apps.profiles.dims import compute_dims
from apps.profiles.models import Profile
from apps.rooms.models import Room, RoomMember

pytestmark = pytest.mark.django_db

BOT_PASSWORD = "demobot123"
MAJOR_CODE = "191"
MAJOR_NAME = "化学工程与工艺"
COLLEGE_CODE = "19"
COLLEGE_NAME = "化工学院"


@pytest.fixture
def catalog():
    college_a = College.objects.create(code="09", name="计算机学院", sort_order=1)
    college_b = College.objects.create(
        code=COLLEGE_CODE, name=COLLEGE_NAME, sort_order=2
    )
    major_a = Major.objects.create(
        code="090",
        name="计算机科学与技术",
        college=college_a,
        sort_order=1,
    )
    major_b = Major.objects.create(
        code=MAJOR_CODE,
        name=MAJOR_NAME,
        college=college_b,
        sort_order=2,
    )
    return {"colleges": (college_a, college_b), "majors": (major_a, major_b)}


@pytest.fixture
def real_catalog():
    """导入真实 ``catalog_2026.json``（31 学院 / 138 专业，含 6 组大小写代码）。"""

    call_command("import_catalog", stdout=io.StringIO())
    majors = list(
        Major.objects.filter(is_active=True, college__is_active=True).order_by(
            "college__code", "code"
        )
    )
    assert len(majors) == 138
    return majors


def run_seed(*args: str) -> str:
    out = io.StringIO()
    call_command("seed_bots", *args, stdout=out)
    return out.getvalue()


def major_index(code: str) -> int:
    codes = list(
        Major.objects.filter(is_active=True, college__is_active=True)
        .order_by("college__code", "code")
        .values_list("code", flat=True)
    )
    return codes.index(code) + 1


def test_seed_bots_creates_scoped_dataset(catalog):
    output = run_seed("--major", MAJOR_CODE)

    assert "seed_bots: ok" in output
    assert "bots: created=20 skipped=0 total=20" in output
    assert "rooms: created=4 skipped=0 members: created=8" in output
    assert "per cell: bots=10 rooms=2" in output

    index = major_index(MAJOR_CODE)
    bots = User.objects.filter(is_bot=True)
    assert bots.count() == 20
    assert bots.filter(gender=User.Gender.MALE).count() == 10
    assert bots.filter(gender=User.Gender.FEMALE).count() == 10

    assert bots.values("nickname").distinct().count() == 20
    for bot in bots:
        assert len(bot.uid) == 10
        assert bot.uid.isdigit()
        assert bot.uid.startswith("0000")
        assert bot.uid[4:7] == f"{index:03d}"
        assert bot.uid[7] == ("1" if bot.gender == User.Gender.MALE else "2")
        assert bot.email == bot_email(MAJOR_CODE, int(bot.uid[8:]), bot.gender)
        assert bot.email == bot.email.lower()
        assert bot.grade == 2026
        assert bot.role == User.Role.STUDENT
        assert bot.status == User.Status.ACTIVE
        assert bot.is_active is True
        assert bot.is_staff is False
        assert bot.bot_enabled is True
        assert bot.college == COLLEGE_NAME
        assert bot.college_code == COLLEGE_CODE
        assert bot.major == MAJOR_NAME
        assert bot.major_code == MAJOR_CODE
        assert bot.check_password(BOT_PASSWORD) is True

    sample = bots.get(uid=bot_uid(index, User.Gender.MALE, 1))
    assert sample.uid == "0000002101"
    assert sample.email == "191bot01m@stu.edu.cn"

    profiles = Profile.objects.filter(user__is_bot=True)
    assert profiles.count() == 20
    for profile in profiles:
        assert profile.completeness == 100
        assert profile.questionnaire_version == QUESTIONNAIRE_VERSION
        assert profile.dims == compute_dims(profile.hard_answers, profile.soft_answers)
        assert len(profile.hard_answers) == 11
        assert len(profile.soft_answers) == 6
        assert 3 <= len(profile.tags) <= 8
        assert 2 <= len(profile.prompts) <= 3
        assert profile.red_lines_confirmed is True
        assert profile.user.is_bot is True

    contacts = ContactInfo.objects.filter(user__is_bot=True)
    assert contacts.count() == 20
    for contact in contacts:
        assert contact.qq is not None
        assert contact.qq.isdigit() and len(contact.qq) == 8
        assert int(contact.qq) > 20_000_000
        assert contact.show_qq is True
        assert contact.wechat is None
        assert contact.phone is None

    rooms = Room.objects.filter(owner__is_bot=True).select_related("owner")
    assert rooms.count() == 4
    assert len({room.code for room in rooms}) == 4
    assert rooms.filter(status=Room.Status.RECRUITING).count() == 4
    assert rooms.filter(capacity=4, member_count=2).count() == 4
    assert set(rooms.values_list("gender", flat=True)) == {"MALE", "FEMALE"}
    for room in rooms:
        assert len(room.code) == 9
        assert room.code.isdigit()
        assert room.code.startswith("9")
        assert room.title.endswith(" 寝")
        assert room.major == MAJOR_NAME
        assert room.major_code == MAJOR_CODE
        assert room.college == COLLEGE_NAME
        assert room.college_code == COLLEGE_CODE
        assert room.gender == room.owner.gender
        assert len(room.tags) == 3

        members = RoomMember.objects.filter(room=room)
        assert members.count() == 2
        assert members.filter(status=RoomMember.Status.ACTIVE).count() == 2
        roles = sorted(members.values_list("role", flat=True))
        assert roles == [RoomMember.Role.MEMBER, RoomMember.Role.OWNER]
        owner_row = members.get(role=RoomMember.Role.OWNER)
        assert owner_row.user_id == room.owner_id

    # 每格恰好 2 间（A/B），且 4 名在寝 Bot 各不相同。
    in_rooms = RoomMember.objects.filter(
        room__owner__is_bot=True,
        status=RoomMember.Status.ACTIVE,
    )
    assert in_rooms.values("user_id").distinct().count() == 8
    for gender in ("MALE", "FEMALE"):
        assert rooms.filter(gender=gender).count() == 2
        assert set(rooms.filter(gender=gender).values_list("title", flat=True)) == {
            f"{MAJOR_NAME}·A 寝",
            f"{MAJOR_NAME}·B 寝",
        }


def test_seed_bots_is_idempotent(catalog):
    first = run_seed("--major", MAJOR_CODE)
    counts = {
        "bots": User.objects.filter(is_bot=True).count(),
        "profiles": Profile.objects.filter(user__is_bot=True).count(),
        "contacts": ContactInfo.objects.filter(user__is_bot=True).count(),
        "rooms": Room.objects.filter(owner__is_bot=True).count(),
        "members": RoomMember.objects.filter(room__owner__is_bot=True).count(),
    }
    uids = set(User.objects.filter(is_bot=True).values_list("uid", flat=True))
    nicknames = set(User.objects.filter(is_bot=True).values_list("nickname", flat=True))

    second = run_seed("--major", MAJOR_CODE)

    assert "bots: created=0 skipped=20 total=20" in second
    assert "rooms: created=0 skipped=4" in second
    assert "members: created=0" in second
    assert "seed_bots: ok" in first
    assert User.objects.filter(is_bot=True).count() == counts["bots"]
    assert Profile.objects.filter(user__is_bot=True).count() == counts["profiles"]
    assert ContactInfo.objects.filter(user__is_bot=True).count() == counts["contacts"]
    assert Room.objects.filter(owner__is_bot=True).count() == counts["rooms"]
    assert (
        RoomMember.objects.filter(room__owner__is_bot=True).count() == counts["members"]
    )
    assert set(User.objects.filter(is_bot=True).values_list("uid", flat=True)) == uids
    assert (
        set(User.objects.filter(is_bot=True).values_list("nickname", flat=True))
        == nicknames
    )


def test_seed_bots_dry_run_writes_nothing(catalog):
    output = run_seed("--major", MAJOR_CODE, "--dry-run")

    assert "seed_bots: dry-run (no database writes)" in output
    assert "bots: would_create=20 skipped=0" in output
    assert "rooms: would_create=4 skipped=0" in output
    assert User.objects.count() == 0
    assert Profile.objects.count() == 0
    assert ContactInfo.objects.count() == 0
    assert Room.objects.count() == 0
    assert RoomMember.objects.count() == 0


def test_seed_bots_filters_by_college_and_gender(catalog):
    output = run_seed("--college", "09", "--gender", "FEMALE")

    assert "scope: colleges=1 majors=1 genders=FEMALE" in output
    assert "bots: created=10 skipped=0 total=10" in output
    assert "rooms: created=2 skipped=0 members: created=4" in output
    bots = User.objects.filter(is_bot=True)
    assert bots.count() == 10
    assert set(bots.values_list("gender", flat=True)) == {"FEMALE"}
    assert set(bots.values_list("major_code", flat=True)) == {"090"}
    assert Room.objects.filter(owner__is_bot=True, gender="FEMALE").count() == 2


def test_seed_bots_reset_keeps_real_users(catalog):
    real = User.objects.create_user(
        email="real@example.com",
        password="Real1234!",
        nickname="真实用户",
        gender=User.Gender.MALE,
        college=COLLEGE_NAME,
        college_code=COLLEGE_CODE,
        major=MAJOR_NAME,
        major_code=MAJOR_CODE,
    )
    real_room = Room.objects.create(
        code="100000001",
        title="真实用户的寝室",
        owner=real,
        capacity=4,
        member_count=1,
        gender=User.Gender.MALE,
        college=COLLEGE_NAME,
        college_code=COLLEGE_CODE,
        major=MAJOR_NAME,
        major_code=MAJOR_CODE,
        status=Room.Status.RECRUITING,
    )
    RoomMember.objects.create(
        room=real_room,
        user=real,
        role=RoomMember.Role.OWNER,
        status=RoomMember.Status.ACTIVE,
    )
    run_seed("--major", MAJOR_CODE)
    assert User.objects.filter(is_bot=True).count() == 20

    output = run_seed("--major", MAJOR_CODE, "--reset")

    assert "reset: deleted bots=20 profiles=20 contacts=20 rooms=4 members=8" in output
    assert "bots: created=20 skipped=0 total=20" in output
    assert User.objects.filter(is_bot=True).count() == 20
    assert User.objects.filter(pk=real.pk).exists()
    assert User.objects.filter(pk=real.pk).get().nickname == "真实用户"
    assert Profile.objects.filter(user_id=real.pk).exists()
    assert Room.objects.filter(pk=real_room.pk).exists()
    assert Room.objects.filter(owner__is_bot=True).count() == 4


def test_seed_bots_reset_without_filters_keeps_real_accounts(catalog):
    real = User.objects.create_user(
        email="real@example.com",
        password="Real1234!",
        nickname="真实用户",
        gender=User.Gender.FEMALE,
        college=COLLEGE_NAME,
        college_code=COLLEGE_CODE,
        major=MAJOR_NAME,
        major_code=MAJOR_CODE,
    )
    run_seed()
    assert User.objects.filter(is_bot=True).count() == 40
    assert Room.objects.filter(owner__is_bot=True).count() == 8

    output = run_seed("--reset")

    assert "bots: created=40 skipped=0 total=40" in output
    assert User.objects.filter(is_bot=True).count() == 40
    assert User.objects.filter(pk=real.pk).exists()
    assert Room.objects.filter(owner__is_bot=True).count() == 8


def test_seed_bots_rejects_unknown_scope(catalog):
    with pytest.raises(CommandError):
        run_seed("--major", "999")
    with pytest.raises(CommandError):
        run_seed("--college", "99")


def test_seed_bots_requires_catalog():
    with pytest.raises(CommandError):
        run_seed("--dry-run")


def test_seed_bots_full_catalog_emails_and_uids_are_unique(real_catalog):
    """T8 回归：真实 138 专业目录下 2760 个邮箱/UID 必须全局唯一。

    catalog_2026.json 里有 6 组仅大小写不同的专业代码（61A/61a 等），
    旧实现把代码统一小写，导致邮箱唯一键冲突；本用例直接覆盖真实目录。
    """

    output = run_seed("--dry-run")
    assert "scope: colleges=31 majors=138 genders=MALE,FEMALE" in output
    assert "bots: would_create=2760 skipped=0" in output
    assert "rooms: would_create=552 skipped=0" in output

    codes = [major.code for major in real_catalog]
    assert len(codes) == 138
    assert len(ambiguous_major_codes(codes)) == 6

    emails = {
        bot_email(code, seq, gender, known_major_codes=codes)
        for code in codes
        for gender in GENDERS
        for seq in range(1, 11)
    }
    uids = {
        bot_uid(index, gender, seq)
        for index, _major in enumerate(real_catalog, start=1)
        for gender in GENDERS
        for seq in range(1, 11)
    }
    assert len(emails) == 2760
    assert len(uids) == 2760

    # 不显式传 known_major_codes 时自动从目录推断歧义（真实目录已导入测试库）。
    assert bot_email("61A", 1, "MALE").startswith("61aubot01")
    assert bot_email("61a", 1, "MALE").startswith("61albot01")
    assert bot_email("61A", 1, "MALE") != bot_email("61a", 1, "MALE")


def test_seed_bots_full_catalog_bulk_create_succeeds(real_catalog):
    """T8 回归：真实目录上一次 bulk_create 必须成功（不再 UniqueViolation）。"""

    output = run_seed()

    assert "bots: created=2760 skipped=0 total=2760" in output
    assert "rooms: created=552 skipped=0 members: created=1104" in output

    bots = User.objects.filter(is_bot=True)
    assert bots.count() == 2760
    assert bots.values("email").distinct().count() == 2760
    assert bots.values("uid").distinct().count() == 2760
    assert Profile.objects.filter(user__is_bot=True).count() == 2760
    assert ContactInfo.objects.filter(user__is_bot=True).count() == 2760
    assert Room.objects.filter(owner__is_bot=True).count() == 552
    assert RoomMember.objects.filter(room__owner__is_bot=True).count() == 1104

    # 6 组大小写变体在库里也是不同账号、不同邮箱。
    upper = bots.get(uid=bot_uid(major_index("61A"), "MALE", 1))
    lower = bots.get(uid=bot_uid(major_index("61a"), "MALE", 1))
    assert upper.email == "61aubot01m@stu.edu.cn"
    assert lower.email == "61albot01m@stu.edu.cn"
    assert upper.email != lower.email

"""``seed_bots``：按 catalog 目录生成 2026 级 Bot 演示账号与样板寝室。

数据形态（docs/待确认-Bot演示账号.md §2、§4.5、§4.6）：

* 31 个学院 / 138 个专业（``catalog`` 启用记录，按 ``college_code, major_code``
  排序编号 1..138）；
* 每个专业 × 2 性别 × 10 号位 = 20 个 Bot（2760 个），``grade=2026``；
* 每个（专业, 性别）2 间 ``RECRUITING`` 寝室（capacity=4、2/4 人），共 552 间；
* 每间寝室 1 条 OWNER + 1 条 MEMBER，共 1104 条在寝关系。

实现约定：

* 全部写入使用 ``bulk_create`` / ``bulk_update``，刻意绕过 ``post_save``
  信号（信号里的 ``get_or_create`` 壳在批量插入后不会重复建）；
* 密码 ``demobot123`` 只做一次 ``make_password``，所有 Bot 复用同一哈希；
* UID / 邮箱 / 昵称 / 画像 / 寝室号全部由 catalog 顺序与 ``apps.core.bots``
  确定性生成器推导，同一输入永远同一输出；
* 命令幂等：已存在的 Bot（按 UID）与寝室（按寝室号）直接跳过；
* ``--reset`` 只删除 ``is_bot=True`` 的账号及其画像/联系方式/寝室/成员，
  真实用户与 admin 不受影响。

用法::

    python manage.py seed_bots
    python manage.py seed_bots --reset
    python manage.py seed_bots --college 19 --gender FEMALE
    python manage.py seed_bots --major 191 --dry-run
"""

from __future__ import annotations

import hashlib
import random
import time
from dataclasses import dataclass
from typing import Any, Iterable

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import GRADE_2026, ContactInfo, User
from apps.catalog.models import Major
from apps.core.bots.generator import (
    bot_email,
    bot_nickname,
    bot_profile_payload,
    bot_uid,
)
from apps.profiles.constants import TAG_SET
from apps.profiles.models import Profile
from apps.profiles.services import recompute_profile
from apps.rooms.models import Room, RoomMember, RoomTransfer

# ---------------------------------------------------------------------------
# 常量（docs/待确认-Bot演示账号.md §2、§4.2、§4.5）
# ---------------------------------------------------------------------------

BOT_PASSWORD = "demobot123"
BOTS_PER_CELL = 10
ROOMS_PER_CELL = 2
ROOM_CAPACITY = int(Room.Capacity.FOUR)
ROOM_MEMBER_COUNT = 2
ROOM_TAG_COUNT = 3
ROOM_CODE_PREFIX = "9"
ROOM_TITLE_MAX_LENGTH = 30
QQ_BASE = 20_000_000

GENDERS: tuple[str, ...] = (User.Gender.MALE, User.Gender.FEMALE)
GENDER_DIGIT = {User.Gender.MALE: "1", User.Gender.FEMALE: "2"}
ROOM_LABELS = ("A", "B")

BOT_GRADE = GRADE_2026


@dataclass(frozen=True)
class MajorSlot:
    """按 catalog 排序编号后的专业（``index`` 即 UID 里的 3 位专业序号）。"""

    index: int
    major: Major


@dataclass(frozen=True)
class BotSlot:
    """一个待生成 Bot 的全部确定性字段。"""

    major_index: int
    major_code: str
    major_name: str
    college_code: str
    college_name: str
    gender: str
    seq: int
    position: int
    uid: str
    email: str
    nickname: str
    qq: str


@dataclass(frozen=True)
class RoomSlot:
    """一间待生成样板寝室及其两名在寝 Bot 的序号。"""

    major_index: int
    major_code: str
    major_name: str
    college_code: str
    college_name: str
    gender: str
    letter: str
    code: str
    title: str
    tags: tuple[str, ...]
    owner_seq: int
    member_seq: int


# ---------------------------------------------------------------------------
# 纯计算辅助（不落库，便于 dry-run 与单测）
# ---------------------------------------------------------------------------


def _load_active_majors() -> list[Major]:
    """按 (college_code, major_code) 返回启用专业；空目录直接报错。"""

    majors = list(
        Major.objects.select_related("college")
        .filter(is_active=True, college__is_active=True)
        .order_by("college__code", "code")
    )
    if not majors:
        raise CommandError(
            "catalog 中没有启用的专业，请先运行 manage.py import_catalog"
        )
    return majors


def _bot_slots(majors: Iterable[Major]) -> list[BotSlot]:
    """生成全量 2760 个 Bot 槽位（昵称按全量顺序累积 ``used``，跨专业唯一）。"""

    major_list = list(majors)
    # 目录里 6 组专业代码仅大小写不同（61A/61a 等），邮箱需在小写域内加区分符。
    known_major_codes = tuple(major.code for major in major_list)
    used: set[str] = set()
    slots: list[BotSlot] = []
    for index, major in enumerate(major_list, start=1):
        for gender in GENDERS:
            gender_offset = 0 if gender == User.Gender.MALE else BOTS_PER_CELL
            for seq in range(1, BOTS_PER_CELL + 1):
                nickname = bot_nickname(major.code, seq, gender, used)
                used.add(nickname)
                position = (index - 1) * BOTS_PER_CELL * 2 + gender_offset + seq
                slots.append(
                    BotSlot(
                        major_index=index,
                        major_code=major.code,
                        major_name=major.name,
                        college_code=major.college.code,
                        college_name=major.college.name,
                        gender=gender,
                        seq=seq,
                        position=position,
                        uid=bot_uid(index, gender, seq),
                        email=bot_email(
                            major.code,
                            seq,
                            gender,
                            known_major_codes=known_major_codes,
                        ),
                        nickname=nickname,
                        qq=str(QQ_BASE + position),
                    )
                )
    return slots


def _room_tags(code: str) -> tuple[str, ...]:
    """按寝室号确定性取 3 个合法标签（``TAG_SET`` 内）。"""

    rng = random.Random(f"bot-room-tags:{code}")
    return tuple(sorted(rng.sample(sorted(TAG_SET), ROOM_TAG_COUNT)))


def _room_title(major_name: str, letter: str) -> str:
    title = f"{major_name}·{letter} 寝"
    if len(title) <= ROOM_TITLE_MAX_LENGTH:
        return title
    keep = ROOM_TITLE_MAX_LENGTH - len(f"·{letter} 寝")
    return f"{major_name[:keep]}·{letter} 寝"


def _base_room_code(major_index: int, gender: str, letter_index: int) -> str:
    suffix = (
        int(
            hashlib.sha256(
                f"bot-room:{major_index}:{gender}:{letter_index}".encode()
            ).hexdigest()[:8],
            16,
        )
        % 1000
    )
    return (
        f"{ROOM_CODE_PREFIX}{major_index:03d}"
        f"{GENDER_DIGIT[gender]}{letter_index}{suffix:03d}"
    )


def _bump_room_code(code: str) -> str:
    suffix = (int(code[-3:]) + 1) % 1000
    return f"{code[:-3]}{suffix:03d}"


def _assign_room_codes(
    slots: list[RoomSlot], foreign_codes: set[str]
) -> list[RoomSlot]:
    """避开真实用户寝室号：仅调整后 3 位，且按固定顺序推进以保证可重算。"""

    claimed: set[str] = set()
    resolved: list[RoomSlot] = []
    for slot in slots:
        code = slot.code
        while code in foreign_codes or code in claimed:
            code = _bump_room_code(code)
        claimed.add(code)
        resolved.append(
            RoomSlot(
                major_index=slot.major_index,
                major_code=slot.major_code,
                major_name=slot.major_name,
                college_code=slot.college_code,
                college_name=slot.college_name,
                gender=slot.gender,
                letter=slot.letter,
                code=code,
                title=slot.title,
                tags=slot.tags,
                owner_seq=slot.owner_seq,
                member_seq=slot.member_seq,
            )
        )
    return resolved


def _room_slots(majors: Iterable[Major]) -> list[RoomSlot]:
    """生成全量 552 间寝室槽位（每格 A/B 两间：房主 seq 1/3，成员 seq 2/4）。"""

    slots: list[RoomSlot] = []
    for index, major in enumerate(majors, start=1):
        for gender in GENDERS:
            for letter_index, letter in enumerate(ROOM_LABELS, start=1):
                base_code = _base_room_code(index, gender, letter_index)
                slots.append(
                    RoomSlot(
                        major_index=index,
                        major_code=major.code,
                        major_name=major.name,
                        college_code=major.college.code,
                        college_name=major.college.name,
                        gender=gender,
                        letter=letter,
                        code=base_code,
                        title=_room_title(major.name, letter),
                        tags=_room_tags(base_code),
                        owner_seq=letter_index * 2 - 1,
                        member_seq=letter_index * 2,
                    )
                )
    return slots


def _foreign_room_codes() -> set[str]:
    """真实用户（owner 非 Bot）占用的寝室号，用于避开冲突。"""

    return {
        code
        for code, owner_is_bot in Room.objects.values_list("code", "owner__is_bot")
        if not owner_is_bot
    }


def _scope_majors(
    indexed: list[MajorSlot],
    *,
    college: str,
    major: str,
) -> list[MajorSlot]:
    scope = indexed
    if college:
        scope = [slot for slot in scope if slot.major.college.code == college]
        if not scope:
            raise CommandError(f"学院 {college} 不存在或没有启用的专业")
    if major:
        scope = [slot for slot in scope if slot.major.code == major]
        if not scope:
            raise CommandError(f"专业 {major} 不存在或未启用")
    return scope


def _scope_genders(gender: str) -> tuple[str, ...]:
    if gender:
        if gender not in GENDERS:
            raise CommandError(f"性别必须是 MALE 或 FEMALE，收到 {gender!r}")
        return (gender,)
    return GENDERS


# ---------------------------------------------------------------------------
# 写入辅助（bulk_create / bulk_update，绕过 post_save）
# ---------------------------------------------------------------------------


def _ensure_user_pks(users: list[User]) -> None:
    missing = [user for user in users if user.pk is None]
    if not missing:
        return
    by_uid = {
        user.uid: user
        for user in User.objects.filter(uid__in=[user.uid for user in missing])
    }
    for user in missing:
        user.pk = by_uid[user.uid].pk


def _create_users(bots: list[BotSlot]) -> list[User]:
    if not bots:
        return []
    hashed = make_password(BOT_PASSWORD)  # 只哈希一次，全量复用
    users = [
        User(
            uid=bot.uid,
            email=bot.email.lower(),
            nickname=bot.nickname,
            gender=bot.gender,
            grade=BOT_GRADE,
            college=bot.college_name,
            college_code=bot.college_code,
            major=bot.major_name,
            major_code=bot.major_code,
            role=User.Role.STUDENT,
            status=User.Status.ACTIVE,
            is_active=True,
            is_staff=False,
            is_superuser=False,
            is_bot=True,
            bot_enabled=True,
            password=hashed,
        )
        for bot in bots
    ]
    User.objects.bulk_create(users, batch_size=500)
    _ensure_user_pks(users)
    return users


def _create_profiles(bots: list[BotSlot], users: list[User]) -> list[Profile]:
    if not users:
        return []
    profiles: list[Profile] = []
    for bot, user in zip(bots, users):
        payload = bot_profile_payload(bot.major_code, bot.seq, bot.gender)
        profiles.append(
            Profile(
                user=user,
                hard_answers=payload["hard_answers"],
                soft_answers=payload["soft_answers"],
                red_lines=payload["red_lines"],
                red_lines_confirmed=payload["red_lines_confirmed"],
                tags=payload["tags"],
                prompts=payload["prompts"],
                questionnaire_version=payload["questionnaire_version"],
            )
        )
    Profile.objects.bulk_create(profiles, batch_size=500)

    # bulk_create 之后按落库答案批量算 dims/completeness，再一次 bulk_update。
    now = timezone.now()
    for profile in profiles:
        recompute_profile(profile, save=False)
        profile.updated_at = now
    Profile.objects.bulk_update(
        profiles,
        ["dims", "completeness", "updated_at"],
        batch_size=500,
    )
    return profiles


def _create_contacts(bots: list[BotSlot], users: list[User]) -> int:
    if not users:
        return 0
    ContactInfo.objects.bulk_create(
        [
            ContactInfo(
                user=user,
                qq=bot.qq,
                wechat=None,
                phone=None,
                show_qq=True,
                show_wechat=False,
                show_phone=False,
            )
            for bot, user in zip(bots, users)
        ],
        batch_size=500,
    )
    return len(users)


def _create_rooms(rooms: list[RoomSlot]) -> tuple[int, int]:
    """创建缺失寝室与成员；返回 ``(rooms_created, members_created)``。"""

    if not rooms:
        return 0, 0

    existing_codes = set(
        Room.objects.filter(code__in=[room.code for room in rooms]).values_list(
            "code", flat=True
        )
    )
    new_rooms = [room for room in rooms if room.code not in existing_codes]
    if not new_rooms:
        return 0, 0

    participant_uids = {
        bot_uid(room.major_index, room.gender, seq)
        for room in new_rooms
        for seq in (room.owner_seq, room.member_seq)
    }
    users_by_uid = {
        user.uid: user for user in User.objects.filter(uid__in=participant_uids)
    }
    missing = participant_uids - set(users_by_uid)
    if missing:
        raise CommandError(f"寝室参与者缺失：{sorted(missing)[:5]}")

    user_ids = [user.pk for user in users_by_uid.values() if user.pk is not None]
    busy = set(
        RoomMember.objects.filter(
            user_id__in=user_ids, status=RoomMember.Status.ACTIVE
        ).values_list("user_id", flat=True)
    )
    conflicts = [uid for uid, user in users_by_uid.items() if user.pk in busy]
    if conflicts:
        raise CommandError(
            "以下 Bot 已有 ACTIVE 寝室，数据不一致，请先 --reset："
            f"{sorted(conflicts)[:5]}"
        )

    room_objects = [
        Room(
            code=room.code,
            title=room.title,
            owner=users_by_uid[bot_uid(room.major_index, room.gender, room.owner_seq)],
            capacity=ROOM_CAPACITY,
            member_count=ROOM_MEMBER_COUNT,
            gender=room.gender,
            college=room.college_name,
            college_code=room.college_code,
            major=room.major_name,
            major_code=room.major_code,
            tags=list(room.tags),
            status=Room.Status.RECRUITING,
        )
        for room in new_rooms
    ]
    Room.objects.bulk_create(room_objects, batch_size=200)

    rooms_by_code = {
        room.code: room
        for room in Room.objects.filter(code__in=[room.code for room in new_rooms])
    }
    members: list[RoomMember] = []
    for slot in new_rooms:
        room = rooms_by_code[slot.code]
        members.append(
            RoomMember(
                room=room,
                user=users_by_uid[
                    bot_uid(slot.major_index, slot.gender, slot.owner_seq)
                ],
                role=RoomMember.Role.OWNER,
                status=RoomMember.Status.ACTIVE,
            )
        )
        members.append(
            RoomMember(
                room=room,
                user=users_by_uid[
                    bot_uid(slot.major_index, slot.gender, slot.member_seq)
                ],
                role=RoomMember.Role.MEMBER,
                status=RoomMember.Status.ACTIVE,
            )
        )
    RoomMember.objects.bulk_create(members, batch_size=500)
    return len(new_rooms), len(members)


def _delete_scoped_bots(
    *, major_codes: set[str], genders: tuple[str, ...]
) -> dict[str, int]:
    """精确删除范围内的 Bot 及其画像/联系方式/寝室/成员；真实用户不动。"""

    bots = User.objects.filter(
        is_bot=True,
        major_code__in=major_codes,
        gender__in=genders,
    )
    rooms = Room.objects.filter(owner__in=bots)
    counts = {
        "bots": bots.count(),
        "profiles": Profile.objects.filter(user__in=bots).count(),
        "contacts": ContactInfo.objects.filter(user__in=bots).count(),
        "rooms": rooms.count(),
        "members": RoomMember.objects.filter(
            Q(room__in=rooms) | Q(user__in=bots)
        ).count(),
    }
    # Room.owner / RoomTransfer.from_owner / to_member 是 PROTECT，先删子表与寝室。
    RoomTransfer.objects.filter(
        Q(room__in=rooms) | Q(from_owner__in=bots) | Q(to_member__in=bots)
    ).delete()
    RoomMember.objects.filter(Q(room__in=rooms) | Q(user__in=bots)).delete()
    rooms.delete()
    bots.delete()
    return counts


# ---------------------------------------------------------------------------
# 命令
# ---------------------------------------------------------------------------


class Command(BaseCommand):
    help = "生成 2026 级 Bot 演示账号（2760）与样板寝室（552），幂等且可过滤。"

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--reset",
            action="store_true",
            help="先删除范围内 is_bot=True 的账号及其画像/联系方式/寝室/成员，再重建",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            dest="dry_run",
            help="只计算规模并打印，不写数据库",
        )
        parser.add_argument(
            "--college",
            default="",
            help="只处理指定学院代码（catalog_college.code）",
        )
        parser.add_argument(
            "--major",
            default="",
            help="只处理指定专业代码（catalog_major.code）",
        )
        parser.add_argument(
            "--gender",
            choices=list(GENDERS),
            default="",
            help="只处理指定性别（MALE/FEMALE）",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        started = time.monotonic()
        college = options["college"].strip()
        major = options["major"].strip()
        gender = options["gender"]
        reset = bool(options["reset"])
        dry_run = bool(options["dry_run"])

        majors = _load_active_majors()
        indexed = [
            MajorSlot(index=index, major=major_item)
            for index, major_item in enumerate(majors, start=1)
        ]
        scope = _scope_majors(indexed, college=college, major=major)
        scope_codes = {slot.major.code for slot in scope}
        scope_genders = _scope_genders(gender)

        all_bot_slots = _bot_slots([slot.major for slot in indexed])
        all_room_slots = _assign_room_codes(
            _room_slots([slot.major for slot in indexed]),
            _foreign_room_codes(),
        )
        bot_slots = [
            slot
            for slot in all_bot_slots
            if slot.major_code in scope_codes and slot.gender in scope_genders
        ]
        room_slots = [
            slot
            for slot in all_room_slots
            if slot.major_code in scope_codes and slot.gender in scope_genders
        ]

        existing_uids = set(
            User.objects.filter(
                is_bot=True,
                major_code__in=scope_codes,
                gender__in=scope_genders,
            ).values_list("uid", flat=True)
        )
        reset_counts: dict[str, int] = {}
        if reset:
            reset_counts = {
                "bots": len(existing_uids),
                "profiles": Profile.objects.filter(
                    user__is_bot=True,
                    user__major_code__in=scope_codes,
                    user__gender__in=scope_genders,
                ).count(),
                "contacts": ContactInfo.objects.filter(
                    user__is_bot=True,
                    user__major_code__in=scope_codes,
                    user__gender__in=scope_genders,
                ).count(),
                "rooms": Room.objects.filter(
                    owner__is_bot=True,
                    owner__major_code__in=scope_codes,
                    owner__gender__in=scope_genders,
                ).count(),
                "members": RoomMember.objects.filter(
                    Q(
                        room__owner__is_bot=True,
                        room__owner__major_code__in=scope_codes,
                        room__owner__gender__in=scope_genders,
                    )
                    | Q(
                        user__is_bot=True,
                        user__major_code__in=scope_codes,
                        user__gender__in=scope_genders,
                    )
                ).count(),
            }

        if dry_run:
            self._report_dry_run(
                scope=scope,
                scope_genders=scope_genders,
                bot_slots=bot_slots,
                room_slots=room_slots,
                existing_uids=existing_uids,
                reset_counts=reset_counts,
                reset=reset,
                started=started,
            )
            return

        created = {"bots": 0, "profiles": 0, "contacts": 0, "rooms": 0, "members": 0}
        with transaction.atomic():
            if reset:
                _delete_scoped_bots(major_codes=scope_codes, genders=scope_genders)
                existing_uids = set()

            missing_bots = [slot for slot in bot_slots if slot.uid not in existing_uids]
            users = _create_users(missing_bots)
            _create_profiles(missing_bots, users)
            created["bots"] = len(users)
            created["profiles"] = len(users)
            created["contacts"] = _create_contacts(missing_bots, users)

            created["rooms"], created["members"] = _create_rooms(room_slots)
            skipped_rooms = len(room_slots) - created["rooms"]

        self._report_ok(
            scope=scope,
            scope_genders=scope_genders,
            bot_slots=bot_slots,
            room_slots=room_slots,
            existing_bots=len(bot_slots) - created["bots"],
            skipped_rooms=skipped_rooms,
            created=created,
            reset_counts=reset_counts,
            started=started,
        )

    # -- 输出 ---------------------------------------------------------------
    def _scope_line(self, scope: Iterable[MajorSlot], genders: tuple[str, ...]) -> str:
        scope = list(scope)
        colleges = {slot.major.college.code for slot in scope}
        return (
            f"scope: colleges={len(colleges)} majors={len(scope)} "
            f"genders={','.join(genders)}"
        )

    def _cell_line(self, bot_slots: list[BotSlot], room_slots: list[RoomSlot]) -> str:
        cells = {(slot.major_code, slot.gender) for slot in bot_slots}
        bots_per_cell = len(bot_slots) // len(cells) if cells else 0
        rooms_per_cell = len(room_slots) // len(cells) if cells else 0
        return f"per cell: bots={bots_per_cell} rooms={rooms_per_cell}"

    def _report_dry_run(
        self,
        *,
        scope: list[MajorSlot],
        scope_genders: tuple[str, ...],
        bot_slots: list[BotSlot],
        room_slots: list[RoomSlot],
        existing_uids: set[str],
        reset_counts: dict[str, int],
        reset: bool,
        started: float,
    ) -> None:
        existing_rooms = Room.objects.filter(
            code__in=[room.code for room in room_slots]
        ).count()
        planned_bots = (
            len(bot_slots)
            if reset
            else len([slot for slot in bot_slots if slot.uid not in existing_uids])
        )
        planned_rooms = len(room_slots) if reset else len(room_slots) - existing_rooms
        self.stdout.write("seed_bots: dry-run (no database writes)")
        self.stdout.write(self._scope_line(scope, scope_genders))
        if reset:
            self.stdout.write(
                "reset: would_delete "
                f"bots={reset_counts['bots']} profiles={reset_counts['profiles']} "
                f"contacts={reset_counts['contacts']} rooms={reset_counts['rooms']} "
                f"members={reset_counts['members']}"
            )
        self.stdout.write(
            f"bots: would_create={planned_bots} skipped={len(bot_slots) - planned_bots}"
        )
        self.stdout.write(
            f"rooms: would_create={planned_rooms} skipped={len(room_slots) - planned_rooms}"
        )
        self.stdout.write(self._cell_line(bot_slots, room_slots))
        self.stdout.write(f"elapsed: {time.monotonic() - started:.1f}s")

    def _report_ok(
        self,
        *,
        scope: list[MajorSlot],
        scope_genders: tuple[str, ...],
        bot_slots: list[BotSlot],
        room_slots: list[RoomSlot],
        existing_bots: int,
        skipped_rooms: int,
        created: dict[str, int],
        reset_counts: dict[str, int],
        started: float,
    ) -> None:
        self.stdout.write("seed_bots: ok")
        self.stdout.write(self._scope_line(scope, scope_genders))
        if reset_counts:
            self.stdout.write(
                "reset: deleted "
                f"bots={reset_counts['bots']} profiles={reset_counts['profiles']} "
                f"contacts={reset_counts['contacts']} rooms={reset_counts['rooms']} "
                f"members={reset_counts['members']}"
            )
        self.stdout.write(
            f"bots: created={created['bots']} skipped={existing_bots} "
            f"total={len(bot_slots)}"
        )
        self.stdout.write(
            f"profiles: created={created['profiles']} "
            f"contacts: created={created['contacts']}"
        )
        self.stdout.write(
            f"rooms: created={created['rooms']} skipped={skipped_rooms} "
            f"members: created={created['members']}"
        )
        self.stdout.write(self._cell_line(bot_slots, room_slots))
        self.stdout.write(f"elapsed: {time.monotonic() - started:.1f}s")

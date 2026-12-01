"""``seed_review_pair``：只创建两个化工审核 demo 账号（v3 §5.3）。

不 seed 40 人、不建 bot；默认已存在则跳过，``--reset`` 只重建这两个账号。
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models.deletion import ProtectedError

from apps.accounts.models import GRADE_2026, ContactInfo, User
from apps.catalog.models import College, Major
from apps.profiles.constants import (
    HARD_OPTION_MAP,
    HARD_QUESTION_ORDER,
    PROMPT_ORDER,
    QUESTIONNAIRE_VERSION,
    RED_LINE_ORDER,
    SOFT_QUESTION_ORDER,
)
from apps.profiles.models import Profile
from apps.profiles.services import recompute_profile

COLLEGE_CODE = "19"
MAJOR_CODE = "191"
PASSWORD = "Demo1234!"

# 两个账号同学院/同专业/同性别，画像选项完全一致，因此必然共享标签。
SHARED_TAGS = ("早睡早起", "作息规律", "安静独处")
PROMPTS = {
    "weekend": "周末喜欢去图书馆自习，晚上回寝室看剧，偶尔和室友一起吃饭。",
    "small_thing": "每天必须喝一杯冰美式，书包里常备耳塞和眼罩。",
}

ACCOUNTS = (
    {
        "email": "demo_hg_01@stu.edu.cn",
        "nickname": "化工审核A",
        "qq": "10000001",
    },
    {
        "email": "demo_hg_02@stu.edu.cn",
        "nickname": "化工审核B",
        "qq": "10000002",
    },
)


def _hard_answers() -> dict[str, str]:
    """每题取第一个合法选项，保证 11 道硬指标全部填写。"""
    return {
        key: next(iter(HARD_OPTION_MAP[key]))
        for key in HARD_QUESTION_ORDER
    }


def _soft_answers() -> dict[str, int]:
    """6 道软指标全部取中位 3 分。"""
    return {key: 3 for key in SOFT_QUESTION_ORDER}


def _prompts() -> dict[str, str]:
    return {key: PROMPTS[key] for key in PROMPT_ORDER if key in PROMPTS}


class Command(BaseCommand):
    help = (
        "只创建两个化工审核 demo 账号（19-化学化工学院 / 191-化学工程与工艺，"
        "画像完整度 100%）；默认已存在则跳过，--reset 只重建这两个账号。"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="先删除这两个 demo 邮箱（只删这两个，不动其他数据）再重建",
        )

    def handle(self, *args, **options):
        college = College.objects.filter(code=COLLEGE_CODE, is_active=True).first()
        major = Major.objects.filter(code=MAJOR_CODE, is_active=True).first()
        if college is None or major is None:
            raise CommandError(
                "catalog 缺少 19-化学化工学院 或 191-化学工程与工艺；"
                "请先运行 `python manage.py import_catalog`。"
            )
        if major.college_id != college.id:
            raise CommandError("catalog 数据异常：191 不属于 19-化学化工学院。")

        emails = [account["email"] for account in ACCOUNTS]
        with transaction.atomic():
            if options["reset"]:
                try:
                    User.objects.filter(email__in=emails).delete()
                except ProtectedError as exc:  # 房主/转让记录 PROTECT
                    raise CommandError(
                        "无法删除旧 demo 账号：仍有关联的寝室或转让记录。"
                        "请先运行 `python manage.py reset_business_data --force`。"
                    ) from exc

            created = 0
            skipped = 0
            for account in ACCOUNTS:
                email = account["email"]
                if User.objects.filter(email=email).exists():
                    skipped += 1
                    self.stdout.write(f"{email} 已存在，跳过")
                    continue

                user = User.objects.create_user(
                    email=email,
                    password=PASSWORD,
                    nickname=account["nickname"],
                    gender=User.Gender.FEMALE,
                    grade=GRADE_2026,
                    college=college.name,
                    college_code=college.code,
                    major=major.name,
                    major_code=major.code,
                    role=User.Role.STUDENT,
                    status=User.Status.ACTIVE,
                )
                ContactInfo.objects.update_or_create(
                    user=user,
                    defaults={
                        "qq": account["qq"],
                        "show_qq": True,
                    },
                )
                profile, _ = Profile.objects.update_or_create(
                    user=user,
                    defaults={
                        "hard_answers": _hard_answers(),
                        "soft_answers": _soft_answers(),
                        "red_lines": list(RED_LINE_ORDER),
                        "red_lines_confirmed": True,
                        "tags": list(SHARED_TAGS),
                        "prompts": _prompts(),
                        "questionnaire_version": QUESTIONNAIRE_VERSION,
                    },
                )
                recompute_profile(profile)
                if profile.completeness != 100:
                    raise CommandError(
                        f"{email} 画像完整度计算为 {profile.completeness}%，预期 100%；"
                        "请检查 profiles.constants 是否变更。"
                    )
                created += 1
                self.stdout.write(f"{email} 已创建（画像 100%）")

        self.stdout.write(
            self.style.SUCCESS(
                f"seed_review_pair 完成：created={created} skipped={skipped}。"
                "两个账号均为 FEMALE、19-化学化工学院、191-化学工程与工艺、2026 级。"
            )
        )

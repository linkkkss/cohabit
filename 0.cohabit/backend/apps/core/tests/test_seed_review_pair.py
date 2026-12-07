"""``seed_review_pair`` 命令测试：只建两个化工审核 demo 账号。"""

from __future__ import annotations

import io

import pytest
from django.core.management import CommandError, call_command

from apps.accounts.models import GRADE_2026, ContactInfo, User
from apps.catalog.models import College, Major
from apps.profiles.constants import (
    HARD_QUESTION_ORDER,
    PROMPT_MAX_LENGTH,
    RED_LINE_ORDER,
    SOFT_QUESTION_ORDER,
)
from apps.profiles.models import Profile

pytestmark = pytest.mark.django_db

DEMO_EMAILS = ("demo_hg_01@stu.edu.cn", "demo_hg_02@stu.edu.cn")
DEMO_PASSWORD = "Demo1234!"


def make_catalog() -> tuple[College, Major]:
    college = College.objects.create(code="19", name="化学化工学院", sort_order=19)
    major = Major.objects.create(
        code="191",
        name="化学工程与工艺",
        college=college,
        sort_order=1,
    )
    return college, major


def run_seed(*args: str) -> str:
    out = io.StringIO()
    call_command("seed_review_pair", *args, stdout=out)
    return out.getvalue()


def test_seed_requires_catalog():
    with pytest.raises(CommandError):
        run_seed()

    assert User.objects.count() == 0


def test_seed_creates_exactly_two_complete_demo_accounts():
    college, major = make_catalog()
    output = run_seed()

    assert "created=2" in output
    assert User.objects.count() == 2
    assert set(User.objects.values_list("email", flat=True)) == set(DEMO_EMAILS)
    assert not User.objects.filter(role=User.Role.ADMIN).exists()

    users = list(User.objects.order_by("email"))
    for index, user in enumerate(users, start=1):
        assert user.email == DEMO_EMAILS[index - 1]
        assert user.nickname == ("林知夏", "周予安")[index - 1]
        assert user.gender == User.Gender.FEMALE
        assert user.grade == GRADE_2026
        assert user.college == college.name
        assert user.college_code == "19"
        assert user.major == major.name
        assert user.major_code == "191"
        assert user.role == User.Role.STUDENT
        assert user.status == User.Status.ACTIVE
        assert user.is_active is True
        assert user.check_password(DEMO_PASSWORD) is True

        profile = user.profile
        assert profile.completeness == 100
        assert profile.questionnaire_version == "v1"
        assert len(profile.hard_answers) == len(HARD_QUESTION_ORDER)
        assert len(profile.soft_answers) == len(SOFT_QUESTION_ORDER)
        assert profile.red_lines_confirmed is True
        assert sorted(profile.red_lines) == sorted(RED_LINE_ORDER)
        assert 3 <= len(profile.tags) <= 8
        assert 2 <= len(profile.prompts) <= 3
        assert all(len(text) <= PROMPT_MAX_LENGTH for text in profile.prompts.values())

        contact = user.contact_info
        assert contact.show_qq is True
        assert contact.qq == f"1000000{index}"

    # 两个账号共享标签，便于审核时看到推荐理由。
    tags_a, tags_b = users[0].profile.tags, users[1].profile.tags
    assert set(tags_a) & set(tags_b)


def test_seed_is_idempotent_and_skips_existing_accounts():
    make_catalog()
    run_seed()
    first_ids = set(User.objects.values_list("id", flat=True))

    output = run_seed()

    assert "created=0" in output
    assert "skipped=2" in output
    assert User.objects.count() == 2
    assert set(User.objects.values_list("id", flat=True)) == first_ids
    assert Profile.objects.count() == 2
    assert ContactInfo.objects.count() == 2


def test_seed_reset_rebuilds_only_the_two_demo_accounts():
    make_catalog()
    run_seed()
    old_ids = set(User.objects.values_list("id", flat=True))

    run_seed("--reset")

    assert User.objects.count() == 2
    new_ids = set(User.objects.values_list("id", flat=True))
    assert old_ids.isdisjoint(new_ids)
    assert set(User.objects.values_list("email", flat=True)) == set(DEMO_EMAILS)
    assert Profile.objects.count() == 2
    assert ContactInfo.objects.count() == 2

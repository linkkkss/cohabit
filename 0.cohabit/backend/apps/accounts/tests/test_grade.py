"""User 年级语义（2026 级入学年份）与目录 code 默认值。"""

from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import GRADE_2026, User, validate_grade

pytestmark = pytest.mark.django_db


def test_grade_defaults_to_2026():
    user = User.objects.create_user(
        email="grade-default@stu.edu.cn",
        password="Xk9#mQ2!zR7",
        nickname="小满",
        gender="MALE",
        college="计算机学院",
    )

    assert user.grade == GRADE_2026 == 2026
    assert user.college_code == ""
    assert user.major_code == ""


def test_grade_validator_accepts_only_2026():
    assert validate_grade(2026) is None

    with pytest.raises(ValidationError) as excinfo:
        validate_grade(2025)

    assert excinfo.value.code == "invalid_grade"

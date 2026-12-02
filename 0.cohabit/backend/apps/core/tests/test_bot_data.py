"""Bot 数据池与确定性生成器测试（``待确认-Bot演示账号.md`` §4.2–§4.4）。

全部为纯函数测试，不写数据库、不依赖 Django 运行时状态。
"""

from __future__ import annotations

import copy
import json
import re

import pytest

from apps.core.bots import generator
from apps.core.bots.generator import (
    BOT_UID_PREFIX,
    GENDERS,
    GENDER_FEMALE,
    GENDER_MALE,
    MAX_MAJOR_INDEX,
    MAX_SEQ,
    UID_LENGTH,
    ambiguous_major_codes,
    bot_email,
    bot_nickname,
    bot_profile_payload,
    bot_uid,
    validate_profile_payload,
)
from apps.core.bots.names import (
    GIVEN_NAMES,
    SURNAMES,
)
from apps.core.bots.profiles import (
    ARCHETYPES,
    PROMPT_TEXT_POOL,
    validate_archetypes,
)
from apps.profiles.constants import (
    HARD_OPTION_MAP,
    HARD_QUESTION_ORDER,
    MAX_PROMPTS,
    MAX_RED_LINES,
    MAX_TAGS,
    MIN_PROMPTS_FOR_COMPLETENESS,
    MIN_TAGS_FOR_COMPLETENESS,
    PROMPT_MAX_LENGTH,
    PROMPT_ORDER,
    QUESTIONNAIRE_VERSION,
    RED_LINE_ORDER,
    SOFT_MAX,
    SOFT_MIN,
    SOFT_QUESTION_ORDER,
    TAG_SET,
    red_line_sort_key,
)

EMAIL_PATTERN = re.compile(r"^[a-z0-9]+bot\d{2}[mw]@stu\.edu\.cn$")
MAJOR_CODES = ("191", "03S", "09J", "17D", "17S", "43S", "59S")
# catalog_2026.json 中 6 组仅大小写不同的专业代码（各是两个不同专业）。
CASE_VARIANT_PAIRS = (
    ("61A", "61a"),
    ("61B", "61b"),
    ("61D", "61d"),
    ("61E", "61e"),
    ("61F", "61f"),
    ("61I", "61i"),
)
CASE_VARIANT_CODES = tuple(code for pair in CASE_VARIANT_PAIRS for code in pair)


# --- UID -------------------------------------------------------------------


@pytest.mark.parametrize("major_index", (1, 7, 138, MAX_MAJOR_INDEX))
@pytest.mark.parametrize("gender", GENDERS)
@pytest.mark.parametrize("seq", (1, 3, MAX_SEQ))
def test_bot_uid_is_ten_digit_prefixed_and_positional(
    major_index: int,
    gender: str,
    seq: int,
):
    uid = bot_uid(major_index, gender, seq)

    assert len(uid) == UID_LENGTH == 10
    assert uid.isdigit()
    assert uid.startswith(BOT_UID_PREFIX)
    assert uid[4:7] == f"{major_index:03d}"
    assert uid[7] == ("1" if gender == GENDER_MALE else "2")
    assert uid[8:] == f"{seq:02d}"


def test_bot_uid_matches_design_example():
    assert bot_uid(7, GENDER_MALE, 3) == "0000007103"
    assert bot_uid(7, GENDER_FEMALE, 3) == "0000007203"
    # 同一输入永远同一输出。
    assert bot_uid(7, GENDER_MALE, 3) == bot_uid(7, GENDER_MALE, 3)


def test_bot_uid_full_catalog_is_unique():
    uids = {
        bot_uid(major_index, gender, seq)
        for major_index in range(1, 139)
        for gender in GENDERS
        for seq in range(1, MAX_SEQ + 1)
    }
    assert len(uids) == 138 * 2 * MAX_SEQ == 2760


@pytest.mark.parametrize(
    ("major_index", "gender", "seq", "error"),
    [
        (0, GENDER_MALE, 1, ValueError),
        (MAX_MAJOR_INDEX + 1, GENDER_MALE, 1, ValueError),
        (1, "UNKNOWN", 1, ValueError),
        (1, GENDER_MALE, 0, ValueError),
        (1, GENDER_MALE, MAX_SEQ + 1, ValueError),
        ("1", GENDER_MALE, 1, TypeError),
        (1, GENDER_MALE, "1", TypeError),
        (True, GENDER_MALE, 1, TypeError),
    ],
)
def test_bot_uid_rejects_invalid_input(major_index, gender, seq, error):
    with pytest.raises(error):
        bot_uid(major_index, gender, seq)


# --- 邮箱 ------------------------------------------------------------------


def test_bot_email_matches_design_examples():
    assert bot_email("191", 1, GENDER_MALE) == "191bot01m@stu.edu.cn"
    assert bot_email("191", 10, GENDER_FEMALE) == "191bot10w@stu.edu.cn"
    # 6 个带字母的专业代码统一小写（与 User.save() 落库行为一致）。
    assert bot_email("03S", 1, GENDER_FEMALE) == "03sbot01w@stu.edu.cn"


@pytest.mark.parametrize("major_code", MAJOR_CODES)
def test_bot_email_format_and_uniqueness(major_code: str):
    emails = set()
    for gender in GENDERS:
        for seq in range(1, MAX_SEQ + 1):
            email = bot_email(major_code, seq, gender)
            assert EMAIL_PATTERN.match(email), email
            emails.add(email)
    assert len(emails) == 2 * MAX_SEQ == 20


def test_bot_email_is_deterministic_and_rejects_bad_input():
    assert bot_email("191", 2, GENDER_MALE) == bot_email("191", 2, GENDER_MALE)
    with pytest.raises(ValueError):
        bot_email("", 1, GENDER_MALE)
    with pytest.raises(ValueError):
        bot_email("191", 0, GENDER_MALE)
    with pytest.raises(ValueError):
        bot_email("191", 1, "UNKNOWN")


def test_ambiguous_major_codes_detects_case_only_duplicates():
    assert ambiguous_major_codes(CASE_VARIANT_CODES) == frozenset(
        code.lower() for pair in CASE_VARIANT_PAIRS for code in pair
    )
    assert ambiguous_major_codes(("191", "192", "61A", "61a")) == frozenset({"61a"})
    assert ambiguous_major_codes(("191", "192", "193")) == frozenset()


def test_bot_email_disambiguates_case_only_major_codes():
    upper = bot_email("61A", 1, GENDER_MALE, known_major_codes=CASE_VARIANT_CODES)
    lower = bot_email("61a", 1, GENDER_MALE, known_major_codes=CASE_VARIANT_CODES)

    assert upper == "61aubot01m@stu.edu.cn"
    assert lower == "61albot01m@stu.edu.cn"
    assert upper != lower

    # 同专业内 20 个邮箱（2 性别 × 10 号位）互不相同。
    for code in CASE_VARIANT_CODES:
        emails = {
            bot_email(code, seq, gender, known_major_codes=CASE_VARIANT_CODES)
            for gender in GENDERS
            for seq in range(1, MAX_SEQ + 1)
        }
        assert len(emails) == 2 * MAX_SEQ == 20

    # 6 组大小写变体两两邮箱不相等。
    for first, second in CASE_VARIANT_PAIRS:
        for gender in GENDERS:
            for seq in range(1, MAX_SEQ + 1):
                assert bot_email(
                    first, seq, gender, known_major_codes=CASE_VARIANT_CODES
                ) != bot_email(
                    second, seq, gender, known_major_codes=CASE_VARIANT_CODES
                )

    # 12 个变体 × 20 个号位 = 240 个邮箱全局唯一。
    all_emails = {
        bot_email(code, seq, gender, known_major_codes=CASE_VARIANT_CODES)
        for code in CASE_VARIANT_CODES
        for gender in GENDERS
        for seq in range(1, MAX_SEQ + 1)
    }
    assert len(all_emails) == 12 * 2 * MAX_SEQ == 240


def test_bot_email_keeps_non_ambiguous_format():
    # 非歧义代码在传入/不传入全量目录列表时都保持原格式。
    assert bot_email("191", 1, GENDER_MALE) == "191bot01m@stu.edu.cn"
    assert (
        bot_email("191", 1, GENDER_MALE, known_major_codes=("191", "192"))
        == "191bot01m@stu.edu.cn"
    )
    assert bot_email("03S", 1, GENDER_FEMALE) == "03sbot01w@stu.edu.cn"
    assert EMAIL_PATTERN.match("61aubot01m@stu.edu.cn")


def test_case_variant_codes_get_independent_nickname_streams():
    upper = [
        bot_nickname("61A", seq, gender, set())
        for gender in GENDERS
        for seq in range(1, MAX_SEQ + 1)
    ]
    lower = [
        bot_nickname("61a", seq, gender, set())
        for gender in GENDERS
        for seq in range(1, MAX_SEQ + 1)
    ]
    assert upper != lower, "61A 与 61a 必须使用各自独立的昵称随机流"


def test_case_variant_codes_get_independent_profile_streams():
    upper = {
        (gender, seq): bot_profile_payload("61A", seq, gender)
        for gender in GENDERS
        for seq in range(1, MAX_SEQ + 1)
    }
    lower = {
        (gender, seq): bot_profile_payload("61a", seq, gender)
        for gender in GENDERS
        for seq in range(1, MAX_SEQ + 1)
    }
    assert upper != lower, "61A 与 61a 必须使用各自独立的画像随机流"


# --- 昵称 ------------------------------------------------------------------


def test_name_pools_have_expected_size_and_no_duplicates():
    assert len(SURNAMES) == 60
    assert len(GIVEN_NAMES) == 120
    assert len(set(SURNAMES)) == 60
    assert len(set(GIVEN_NAMES)) == 120
    assert (
        len({surname + given for surname in SURNAMES for given in GIVEN_NAMES}) == 7200
    )


@pytest.mark.parametrize("major_code", MAJOR_CODES)
def test_bot_nickname_same_major_20_unique(major_code: str):
    used: set[str] = set()
    names: list[str] = []
    for gender in GENDERS:
        for seq in range(1, MAX_SEQ + 1):
            name = bot_nickname(major_code, seq, gender, used)
            assert name not in used
            used.add(name)
            names.append(name)

    assert len(names) == 20
    assert len(set(names)) == 20
    for name in names:
        assert 2 <= len(name) <= 3
        assert name[0] in SURNAMES
        assert name[1:] in GIVEN_NAMES


def test_bot_nickname_is_deterministic_and_does_not_mutate_used():
    first = bot_nickname("191", 1, GENDER_MALE, set())
    assert first == bot_nickname("191", 1, GENDER_MALE, set())

    used = {first}
    before = set(used)
    second = bot_nickname("191", 1, GENDER_MALE, used)
    assert used == before, "生成器不应修改调用方传入的 used"
    assert second != first


def test_bot_nickname_differs_for_other_major_or_slot():
    used: set[str] = set()
    names = [
        bot_nickname("191", 1, GENDER_MALE, used),
        bot_nickname("191", 2, GENDER_MALE, used),
        bot_nickname("191", 1, GENDER_FEMALE, used),
        bot_nickname("192", 1, GENDER_MALE, used),
    ]
    assert len(set(names)) == len(names)


def test_bot_nickname_rejects_invalid_input():
    with pytest.raises(ValueError):
        bot_nickname("191", 0, GENDER_MALE, set())
    with pytest.raises(ValueError):
        bot_nickname("191", MAX_SEQ + 1, GENDER_MALE, set())
    with pytest.raises(ValueError):
        bot_nickname("191", 1, "UNKNOWN", set())


# --- 画像原型 --------------------------------------------------------------


def test_archetypes_cover_questionnaire_constants():
    validate_archetypes()

    assert len(ARCHETYPES) == 6
    seen_red_lines: set[str] = set()
    for archetype in ARCHETYPES:
        assert set(archetype.hard) == set(HARD_QUESTION_ORDER)
        for key in HARD_QUESTION_ORDER:
            assert archetype.hard[key] in HARD_OPTION_MAP[key]

        assert set(archetype.soft) == set(SOFT_QUESTION_ORDER)
        for value in archetype.soft.values():
            assert SOFT_MIN <= value <= SOFT_MAX

        assert 0 <= len(archetype.red_lines) <= 3
        assert set(archetype.red_lines) <= set(RED_LINE_ORDER)
        seen_red_lines.update(archetype.red_lines)

        assert 3 <= len(archetype.tags) <= 6
        assert set(archetype.tags) <= TAG_SET

        assert 2 <= len(archetype.prompts) <= MAX_PROMPTS
        assert set(archetype.prompts) <= set(PROMPT_ORDER)

    assert seen_red_lines == set(RED_LINE_ORDER), "6 套原型必须覆盖全部 9 条红线"


def test_prompt_text_pool_is_legal():
    assert set(PROMPT_TEXT_POOL) == set(PROMPT_ORDER)
    for texts in PROMPT_TEXT_POOL.values():
        assert texts
        for text in texts:
            assert isinstance(text, str) and text.strip()
            assert len(text) <= PROMPT_MAX_LENGTH
            assert len(text.splitlines()) == 1


# --- 画像 payload ----------------------------------------------------------


@pytest.mark.parametrize("major_code", MAJOR_CODES)
@pytest.mark.parametrize("gender", GENDERS)
@pytest.mark.parametrize("seq", (1, 5, MAX_SEQ))
def test_bot_profile_payload_is_legal(major_code: str, gender: str, seq: int):
    payload = bot_profile_payload(major_code, seq, gender)
    validate_profile_payload(payload)

    assert set(payload["hard_answers"]) == set(HARD_QUESTION_ORDER)
    assert len(payload["hard_answers"]) == 11
    for key, value in payload["hard_answers"].items():
        assert value in HARD_OPTION_MAP[key]

    assert set(payload["soft_answers"]) == set(SOFT_QUESTION_ORDER)
    assert len(payload["soft_answers"]) == 6
    for value in payload["soft_answers"].values():
        assert SOFT_MIN <= value <= SOFT_MAX

    red_lines = payload["red_lines"]
    assert isinstance(red_lines, list)
    assert len(red_lines) <= MAX_RED_LINES
    assert set(red_lines) <= set(RED_LINE_ORDER)
    assert red_lines == sorted(red_lines, key=red_line_sort_key)

    tags = payload["tags"]
    assert MIN_TAGS_FOR_COMPLETENESS <= len(tags) <= MAX_TAGS
    assert set(tags) <= TAG_SET
    assert len(set(tags)) == len(tags)

    prompts = payload["prompts"]
    assert MIN_PROMPTS_FOR_COMPLETENESS <= len(prompts) <= MAX_PROMPTS
    assert set(prompts) <= set(PROMPT_ORDER)
    for text in prompts.values():
        assert len(text) <= PROMPT_MAX_LENGTH

    assert payload["red_lines_confirmed"] is True
    assert payload["questionnaire_version"] == QUESTIONNAIRE_VERSION


def test_bot_profile_payload_is_deterministic_and_varies():
    first = bot_profile_payload("191", 1, GENDER_MALE)
    second = bot_profile_payload("191", 1, GENDER_MALE)
    assert first == second

    digests = {
        json.dumps(
            bot_profile_payload("191", seq, gender),
            ensure_ascii=False,
            sort_keys=True,
        )
        for gender in GENDERS
        for seq in range(1, MAX_SEQ + 1)
    }
    assert len(digests) >= 10, "同专业 20 个 Bot 的画像不应完全雷同"


def test_profile_payload_covers_all_red_lines_over_catalog():
    seen: set[str] = set()
    for major_index in range(1, 139):
        major_code = f"{major_index:03d}"
        for gender in GENDERS:
            for seq in range(1, MAX_SEQ + 1):
                seen.update(bot_profile_payload(major_code, seq, gender)["red_lines"])
    assert seen == set(RED_LINE_ORDER)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda payload: payload["hard_answers"].pop("smoke"),
        lambda payload: payload["hard_answers"].update({"smoke": "maybe"}),
        lambda payload: payload["soft_answers"].update({"clean": SOFT_MAX + 1}),
        lambda payload: payload["soft_answers"].update({"clean": True}),
        lambda payload: payload["red_lines"].append("unknown"),
        lambda payload: payload["tags"].clear(),
        lambda payload: payload["tags"].append("不存在的标签"),
        lambda payload: payload["prompts"].clear(),
        lambda payload: payload.update({"questionnaire_version": "v2"}),
        lambda payload: payload.update({"red_lines_confirmed": False}),
    ],
)
def test_validate_profile_payload_rejects_illegal_values(mutate):
    payload = copy.deepcopy(bot_profile_payload("191", 1, GENDER_MALE))
    mutate(payload)
    with pytest.raises(ValueError):
        validate_profile_payload(payload)


def test_generator_module_exports_expected_functions():
    for name in ("bot_uid", "bot_email", "bot_nickname", "bot_profile_payload"):
        assert callable(getattr(generator, name))

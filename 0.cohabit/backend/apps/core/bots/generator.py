"""Bot 数据的确定性生成器（纯函数，不写库、不依赖 Django）。

对应 ``待确认-Bot演示账号.md`` §4.2–§4.4：

- ``bot_uid``：``0000 + 专业序号(3) + 性别位(1) + 序号(2)``，10 位纯数字；
- ``bot_email``：``{major_code}bot{seq:02d}{m|w}@stu.edu.cn``；目录内存在仅大小写
  不同的专业代码（如 ``61A`` / ``61a``）时，在小写代码后加一位区分符——含大写变体
  加 ``u``（``61aubot01m@``）、全小写变体加 ``l``（``61albot01m@``），避免落库时
  ``User.save()`` 统一小写造成邮箱唯一键冲突；
- ``bot_nickname``：按**原始专业代码**（保留大小写）播种的确定性 RNG，同专业 20 个
  互不重名；大小写不同的两个专业各自拥有独立随机流；
- ``bot_profile_payload``：问卷 v1 合法画像（硬指标/软指标/红线/标签/prompt）。

同一输入永远得到同一输出；本模块不修改传入的 ``used`` 集合。
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any, Final

from apps.core.bots.names import GIVEN_NAMES, SURNAMES
from apps.core.bots.profiles import (
    ARCHETYPES,
    PROMPT_TEXT_POOL,
    Archetype,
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
    PROMPT_MAX_LINES,
    PROMPT_ORDER,
    QUESTIONNAIRE_VERSION,
    RED_LINE_ORDER,
    SOFT_MAX,
    SOFT_MIN,
    SOFT_QUESTION_ORDER,
    SUPPORTED_QUESTIONNAIRE_VERSIONS,
    TAG_ORDER,
    TAG_SET,
    red_line_sort_key,
)

BOT_UID_PREFIX: Final = "0000"
UID_LENGTH: Final = 10
MAX_MAJOR_INDEX: Final = 999
MAX_SEQ: Final = 10
GENDER_MALE: Final = "MALE"
GENDER_FEMALE: Final = "FEMALE"
GENDERS: Final = (GENDER_MALE, GENDER_FEMALE)
EMAIL_DOMAIN: Final = "stu.edu.cn"
# 歧义专业代码（小写后重复）的邮箱区分符：原始代码含大写 → u，全小写 → l。
AMBIGUOUS_UPPER_EMAIL_MARKER: Final = "u"
AMBIGUOUS_LOWER_EMAIL_MARKER: Final = "l"

# 每套原型最多替换 1–2 道硬指标（§4.4：20% 概率制造个体差异）。
HARD_MUTATION_RATE: Final = 0.2
HARD_MUTATION_COUNTS: Final = (1, 2)
# §4.4：标签 3–6 个、红线 0–3 条；prompt 2–3 条。
BOT_TAG_MIN: Final = 3
BOT_TAG_MAX: Final = 6
BOT_RED_LINE_MAX: Final = 3

_UID_GENDER_DIGIT: Final = {GENDER_MALE: "1", GENDER_FEMALE: "2"}
_EMAIL_GENDER_SUFFIX: Final = {GENDER_MALE: "m", GENDER_FEMALE: "w"}
_NICKNAME_POOL_SIZE: Final = len(SURNAMES) * len(GIVEN_NAMES)


def _validate_int(value: int, *, name: str, minimum: int, maximum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} 必须是整数")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须在 {minimum}..{maximum} 之间")


def _validate_major_index(major_index: int) -> None:
    _validate_int(
        major_index,
        name="major_index",
        minimum=1,
        maximum=MAX_MAJOR_INDEX,
    )


def _validate_seq(seq: int) -> None:
    _validate_int(seq, name="seq", minimum=1, maximum=MAX_SEQ)


def _validate_gender(gender: str) -> None:
    if gender not in GENDERS:
        raise ValueError(f"gender 必须是 {GENDERS} 之一")


def _strip_major_code(major_code: str) -> str:
    """去首尾空白并保留大小写（昵称/画像随机流的种子用原始代码）。"""

    if not isinstance(major_code, str):
        raise TypeError("major_code 必须是字符串")
    code = major_code.strip()
    if not code:
        raise ValueError("major_code 不能为空")
    return code


def _normalize_major_code(major_code: str) -> str:
    """去空格并小写：``User.save()`` 落库时同样会把邮箱转小写。"""

    return _strip_major_code(major_code).lower()


def ambiguous_major_codes(major_codes: Iterable[str]) -> frozenset[str]:
    """返回「小写后在目录内出现 ≥2 次」的专业代码集合（小写形式）。

    目录里确有 6 组仅大小写不同的专业代码（``61A``/``61a`` 等），它们的
    小写代码相同；邮箱必须在小写域内加区分符才能通过 ``accounts_user_email_key``。
    """

    counts: Counter[str] = Counter()
    for code in major_codes:
        if not isinstance(code, str):
            continue
        normalized = code.strip().lower()
        if normalized:
            counts[normalized] += 1
    return frozenset(code for code, count in counts.items() if count >= 2)


def _catalog_major_codes() -> tuple[str, ...] | None:
    """尽力从目录读取全量启用专业代码；无 Django/数据库时返回 ``None``。

    仅在 ``bot_email`` 未显式传入 ``known_major_codes`` 时调用，避免模块导入期
    依赖 Django；种子命令总是显式传入全量目录代码。
    """

    try:
        from apps.catalog.models import Major
    except Exception:  # pragma: no cover - 非 Django 环境下不可导入
        return None
    try:
        return tuple(
            Major.objects.filter(is_active=True, college__is_active=True).values_list(
                "code", flat=True
            )
        )
    except Exception:  # pragma: no cover - 数据库不可用/未迁移
        return None


def _is_ambiguous_major_code(
    major_code: str,
    known_major_codes: Iterable[str] | None,
) -> bool:
    if known_major_codes is None:
        known = _catalog_major_codes()
        if not known:  # pragma: no cover - 纯函数环境或空目录
            return False
    else:
        known = tuple(known_major_codes)
    normalized = _normalize_major_code(major_code)
    return (
        sum(
            1
            for code in known
            if isinstance(code, str) and code.strip().lower() == normalized
        )
        >= 2
    )


def _ambiguity_marker(raw_code: str) -> str:
    """含大写字母的变体用 ``u``、全小写变体用 ``l``。"""

    if any(char.isupper() for char in raw_code):
        return AMBIGUOUS_UPPER_EMAIL_MARKER
    return AMBIGUOUS_LOWER_EMAIL_MARKER


def bot_uid(major_index: int, gender: str, seq: int) -> str:
    """生成 10 位纯数字 Bot UID：``0000 + 专业序号(3) + 性别位(1) + 序号(2)``。

    例：``bot_uid(7, "MALE", 3) == "0000007103"``（007 专业 · 男 · 03 号）。
    """

    _validate_major_index(major_index)
    _validate_gender(gender)
    _validate_seq(seq)
    uid = f"{BOT_UID_PREFIX}{major_index:03d}{_UID_GENDER_DIGIT[gender]}{seq:02d}"
    if len(uid) != UID_LENGTH:  # pragma: no cover - 参数范围已保证
        raise ValueError(f"UID 长度必须是 {UID_LENGTH}：{uid!r}")
    return uid


def bot_email(
    major_code: str,
    seq: int,
    gender: str,
    *,
    known_major_codes: Iterable[str] | None = None,
) -> str:
    """生成 Bot 邮箱（统一小写）：``{code}bot{seq:02d}{m|w}@stu.edu.cn``。

    当 ``known_major_codes`` 中某小写代码出现 ≥2 次（目录里 6 组仅大小写不同的
    专业代码），在小写代码后加一位区分符：含大写变体加 ``u``、全小写变体加
    ``l``，例如 ``61A`` → ``61aubot01m@stu.edu.cn``、``61a`` →
    ``61albot01m@stu.edu.cn``；非歧义代码保持原格式（``191bot01m@...``）。

    ``known_major_codes`` 缺省（``None``）时尝试从目录数据库读取全量启用代码；
    读取不到（纯函数环境）则按非歧义处理。该参数只用于判断歧义，不改变种子。
    """

    raw_code = _strip_major_code(major_code)
    _validate_seq(seq)
    _validate_gender(gender)
    code = raw_code.lower()
    if _is_ambiguous_major_code(raw_code, known_major_codes):
        code += _ambiguity_marker(raw_code)
    suffix = _EMAIL_GENDER_SUFFIX[gender]
    return f"{code}bot{seq:02d}{suffix}@{EMAIL_DOMAIN}"


@lru_cache(maxsize=8)
def _nickname_pool(major_code: str) -> tuple[str, ...]:
    """按原始专业代码（保留大小写）播种的确定性洗牌结果（缓存少量专业）。"""

    pool = [surname + given for surname in SURNAMES for given in GIVEN_NAMES]
    random.Random(f"bot:{major_code}").shuffle(pool)
    return tuple(pool)


def _nickname_start_index(gender: str, seq: int) -> int:
    """男生占 0–9 号位、女生占 10–19 号位，保证同专业 20 个起点互不相同。"""

    base = 0 if gender == GENDER_MALE else MAX_SEQ
    return base + seq - 1


def bot_nickname(major_code: str, seq: int, gender: str, used: set[str]) -> str:
    """从按**原始专业代码**（保留大小写）洗牌的昵称池取一个未被占用的名字。

    同一 ``major_code`` 下 20 个 Bot（男女各 10）起点互不相同，因此天然不重名；
    仅大小写不同的专业代码（``61A`` / ``61a``）拥有各自独立的随机流。
    ``used`` 用于跨专业全局去重，本函数只读不写，调用方负责把结果加入 ``used``。
    """

    code = _strip_major_code(major_code)
    _validate_seq(seq)
    _validate_gender(gender)
    taken = used if used is not None else frozenset()
    pool = _nickname_pool(code)
    start = _nickname_start_index(gender, seq)
    for offset in range(len(pool)):
        candidate = pool[(start + offset) % len(pool)]
        if candidate not in taken:
            return candidate
    raise ValueError(f"昵称池已耗尽：{_NICKNAME_POOL_SIZE} 个组合全部被占用")


def _hard_answers(archetype: Archetype, rng: random.Random) -> dict[str, str]:
    answers = dict(archetype.hard)
    if rng.random() < HARD_MUTATION_RATE:
        keys = rng.sample(
            HARD_QUESTION_ORDER,
            rng.choice(HARD_MUTATION_COUNTS),
        )
        for key in keys:
            answers[key] = rng.choice(tuple(HARD_OPTION_MAP[key]))
    return answers


def _soft_answers(archetype: Archetype, rng: random.Random) -> dict[str, int]:
    answers: dict[str, int] = {}
    for key in SOFT_QUESTION_ORDER:
        value = archetype.soft[key] + rng.choice((-1, 0, 0, 1))
        answers[key] = min(SOFT_MAX, max(SOFT_MIN, value))
    return answers


def _red_lines(archetype: Archetype, rng: random.Random) -> list[str]:
    candidates = tuple(archetype.red_lines)
    upper = min(BOT_RED_LINE_MAX, len(candidates))
    count = rng.randrange(0, upper + 1)
    picked = rng.sample(candidates, count) if count else []
    return sorted(picked, key=red_line_sort_key)


def _tags(archetype: Archetype, rng: random.Random) -> list[str]:
    tags = list(dict.fromkeys(archetype.tags))
    upper = min(BOT_TAG_MAX, MAX_TAGS)
    target = rng.randint(max(BOT_TAG_MIN, len(tags)), upper)
    pool = [tag for tag in TAG_ORDER if tag not in tags]
    tags.extend(rng.sample(pool, target - len(tags)))
    return tags


def _prompts(archetype: Archetype, rng: random.Random) -> dict[str, str]:
    prompts: dict[str, str] = {}
    for key in archetype.prompts:
        texts = PROMPT_TEXT_POOL[key]
        prompts[key] = texts[rng.randrange(len(texts))]
    return prompts


def bot_profile_payload(
    major_code: str,
    seq: int,
    gender: str,
) -> dict[str, Any]:
    """生成一份问卷 v1 合法、``completeness == 100`` 的画像 payload。

    结构对齐 ``seed_demo.profile_payload()``；``dims``/``completeness`` 由调用方
    交给 ``apps.profiles.services.recompute_profile`` 计算，本函数不落库。
    """

    code = _strip_major_code(major_code)
    _validate_seq(seq)
    _validate_gender(gender)
    rng = random.Random(f"bot-profile:{code}:{gender}:{seq}")
    archetype = ARCHETYPES[rng.randrange(len(ARCHETYPES))]
    payload: dict[str, Any] = {
        "hard_answers": _hard_answers(archetype, rng),
        "soft_answers": _soft_answers(archetype, rng),
        "red_lines": _red_lines(archetype, rng),
        "red_lines_confirmed": True,
        "tags": _tags(archetype, rng),
        "prompts": _prompts(archetype, rng),
        "questionnaire_version": QUESTIONNAIRE_VERSION,
    }
    validate_profile_payload(payload)
    return payload


def validate_profile_payload(payload: Mapping[str, Any]) -> None:
    """校验画像 payload 是否落在问卷 v1 的合法集合内，不合规抛 ``ValueError``。"""

    if not isinstance(payload, Mapping):
        raise TypeError("画像 payload 必须是映射")

    hard = payload.get("hard_answers")
    if not isinstance(hard, Mapping) or set(hard) != set(HARD_QUESTION_ORDER):
        raise ValueError("hard_answers 必须恰好包含 11 道硬指标")
    for key in HARD_QUESTION_ORDER:
        value = hard[key]
        if value not in HARD_OPTION_MAP[key]:
            raise ValueError(f"hard_answers[{key!r}] 取值不合法：{value!r}")

    soft = payload.get("soft_answers")
    if not isinstance(soft, Mapping) or set(soft) != set(SOFT_QUESTION_ORDER):
        raise ValueError("soft_answers 必须恰好包含 6 道软指标")
    for key in SOFT_QUESTION_ORDER:
        value = soft[key]
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not SOFT_MIN <= value <= SOFT_MAX
        ):
            raise ValueError(
                f"soft_answers[{key!r}] 必须是 {SOFT_MIN}..{SOFT_MAX} 的整数：{value!r}"
            )

    red_lines = payload.get("red_lines")
    if not isinstance(red_lines, list):
        raise ValueError("red_lines 必须是列表")
    if len(red_lines) > MAX_RED_LINES:
        raise ValueError(f"red_lines 最多 {MAX_RED_LINES} 条")
    for red_line_id in red_lines:
        if not isinstance(red_line_id, str) or red_line_id not in RED_LINE_ORDER:
            raise ValueError(f"red_lines 含非法 id：{red_line_id!r}")
    if len(set(red_lines)) != len(red_lines):
        raise ValueError("red_lines 不能重复")

    tags = payload.get("tags")
    if not isinstance(tags, list):
        raise ValueError("tags 必须是列表")
    if not MIN_TAGS_FOR_COMPLETENESS <= len(tags) <= MAX_TAGS:
        raise ValueError(f"tags 数量必须在 {MIN_TAGS_FOR_COMPLETENESS}..{MAX_TAGS}")
    for tag in tags:
        if not isinstance(tag, str) or tag not in TAG_SET:
            raise ValueError(f"tags 含非法标签：{tag!r}")
    if len(set(tags)) != len(tags):
        raise ValueError("tags 不能重复")

    prompts = payload.get("prompts")
    if not isinstance(prompts, Mapping):
        raise ValueError("prompts 必须是映射")
    if not MIN_PROMPTS_FOR_COMPLETENESS <= len(prompts) <= MAX_PROMPTS:
        raise ValueError(
            f"prompts 数量必须在 {MIN_PROMPTS_FOR_COMPLETENESS}..{MAX_PROMPTS}"
        )
    for prompt_key, text in prompts.items():
        if prompt_key not in PROMPT_ORDER:
            raise ValueError(f"prompts 含非法 key：{prompt_key!r}")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"prompts[{prompt_key!r}] 必须是非空字符串")
        if len(text) > PROMPT_MAX_LENGTH:
            raise ValueError(f"prompts[{prompt_key!r}] 超过 {PROMPT_MAX_LENGTH} 字")
        if len(text.splitlines()) > PROMPT_MAX_LINES:
            raise ValueError(f"prompts[{prompt_key!r}] 超过 {PROMPT_MAX_LINES} 行")

    if payload.get("red_lines_confirmed") is not True:
        raise ValueError("red_lines_confirmed 必须为 True")
    version = payload.get("questionnaire_version")
    if version not in SUPPORTED_QUESTIONNAIRE_VERSIONS:
        raise ValueError(f"questionnaire_version 不合法：{version!r}")


__all__ = [
    "AMBIGUOUS_LOWER_EMAIL_MARKER",
    "AMBIGUOUS_UPPER_EMAIL_MARKER",
    "BOT_RED_LINE_MAX",
    "BOT_TAG_MAX",
    "BOT_TAG_MIN",
    "BOT_UID_PREFIX",
    "EMAIL_DOMAIN",
    "GENDERS",
    "GENDER_FEMALE",
    "GENDER_MALE",
    "MAX_MAJOR_INDEX",
    "MAX_SEQ",
    "UID_LENGTH",
    "ambiguous_major_codes",
    "bot_email",
    "bot_nickname",
    "bot_profile_payload",
    "bot_uid",
    "validate_profile_payload",
]

"""Bot 画像原型：6 套作息原型 + prompt 文案池。

每套原型都给全 ``apps.profiles.constants`` 里的 11 道硬指标、6 道软指标，
并挑出该原型常见的红线、标签与 prompt 组合；6 套原型合起来覆盖全部
9 条红线与 6 个 prompt key。``apps.core.bots.generator`` 在此之上做确定性
抖动，生成问卷 v1 合法范围内的画像 payload。

本模块只放数据与只读校验，不访问数据库。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Mapping

from apps.profiles.constants import (
    HARD_OPTION_MAP,
    HARD_QUESTION_ORDER,
    MAX_PROMPTS,
    PROMPT_MAX_LENGTH,
    PROMPT_MAX_LINES,
    PROMPT_ORDER,
    RED_LINE_ORDER,
    SOFT_MAX,
    SOFT_MIN,
    SOFT_QUESTION_ORDER,
    TAG_SET,
)


@dataclass(frozen=True)
class Archetype:
    """一套作息原型：硬指标/软指标答案 + 该原型的红线、标签、prompt。"""

    key: str
    label: str
    hard: Mapping[str, str]
    soft: Mapping[str, int]
    red_lines: tuple[str, ...]
    tags: tuple[str, ...]
    prompts: tuple[str, ...]


ARCHETYPES: Final[tuple[Archetype, ...]] = (
    Archetype(
        key="early_bird",
        label="早睡早起型",
        hard={
            "smoke": "no",
            "sleep_time": "before23",
            "wake_time": "before7",
            "late_return": "never",
            "snore": "no",
            "pet": "no_pet",
            "visitor_freq": "never",
            "alcohol": "never",
            "game_noise": "never",
            "ac_temp": "medium",
            "clean_freq": "daily",
        },
        soft={
            "clean": 4,
            "social": 2,
            "noise": 4,
            "boundary": 4,
            "spend": 3,
            "sleep_regular": 5,
        },
        red_lines=("smoke", "late_return", "alcohol"),
        tags=("早睡早起", "作息规律", "自习搭子", "猫派", "耳机党"),
        prompts=("weekend", "sleep_summary"),
    ),
    Archetype(
        key="night_owl",
        label="夜猫子型",
        hard={
            "smoke": "no",
            "sleep_time": "after01",
            "wake_time": "after9",
            "late_return": "often",
            "snore": "mild",
            "pet": "ok",
            "visitor_freq": "sometimes",
            "alcohol": "social",
            "game_noise": "sometimes",
            "ac_temp": "cool",
            "clean_freq": "weekly",
        },
        soft={
            "clean": 2,
            "social": 3,
            "noise": 2,
            "boundary": 3,
            "spend": 3,
            "sleep_regular": 1,
        },
        red_lines=("snore", "visitor_freq", "clean_low"),
        tags=("夜猫子", "游戏搭子", "奶茶党", "外卖常客", "闹钟困难户"),
        prompts=("weekend", "small_thing"),
    ),
    Archetype(
        key="balanced",
        label="均衡型",
        hard={
            "smoke": "no",
            "sleep_time": "23_00",
            "wake_time": "7_8",
            "late_return": "rarely",
            "snore": "no",
            "pet": "ok",
            "visitor_freq": "rarely",
            "alcohol": "never",
            "game_noise": "headphones",
            "ac_temp": "medium",
            "clean_freq": "2_3_week",
        },
        soft={
            "clean": 3,
            "social": 3,
            "noise": 3,
            "boundary": 3,
            "spend": 3,
            "sleep_regular": 4,
        },
        red_lines=("smoke", "pet"),
        tags=("午睡党", "物品归位", "食堂党", "电影迷"),
        prompts=("vibe", "small_thing"),
    ),
    Archetype(
        key="social",
        label="社交型",
        hard={
            "smoke": "no",
            "sleep_time": "00_01",
            "wake_time": "8_9",
            "late_return": "sometimes",
            "snore": "no",
            "pet": "ok",
            "visitor_freq": "often",
            "alcohol": "social",
            "game_noise": "sometimes",
            "ac_temp": "medium",
            "clean_freq": "2_3_week",
        },
        soft={
            "clean": 3,
            "social": 5,
            "noise": 2,
            "boundary": 2,
            "spend": 4,
            "sleep_regular": 2,
        },
        red_lines=("clean_low", "ac_dc"),
        tags=("社牛", "喜欢聚餐", "一起运动", "音乐现场"),
        prompts=("weekend", "vibe", "visitor_expect"),
    ),
    Archetype(
        key="quiet",
        label="安静型",
        hard={
            "smoke": "no",
            "sleep_time": "00_01",
            "wake_time": "8_9",
            "late_return": "rarely",
            "snore": "no",
            "pet": "no_pet",
            "visitor_freq": "never",
            "alcohol": "never",
            "game_noise": "never",
            "ac_temp": "warm",
            "clean_freq": "daily",
        },
        soft={
            "clean": 5,
            "social": 1,
            "noise": 5,
            "boundary": 5,
            "spend": 2,
            "sleep_regular": 3,
        },
        red_lines=("smoke", "game_noise", "visitor_freq"),
        tags=("社恐", "安静独处", "需要私人空间", "阅读", "耳机党"),
        prompts=("cannot_accept", "visitor_expect", "vibe"),
    ),
    Archetype(
        key="regular",
        label="规律型",
        hard={
            "smoke": "no",
            "sleep_time": "23_00",
            "wake_time": "7_8",
            "late_return": "rarely",
            "snore": "no",
            "pet": "no_pet",
            "visitor_freq": "rarely",
            "alcohol": "never",
            "game_noise": "headphones",
            "ac_temp": "medium",
            "clean_freq": "2_3_week",
        },
        soft={
            "clean": 4,
            "social": 3,
            "noise": 4,
            "boundary": 4,
            "spend": 3,
            "sleep_regular": 4,
        },
        red_lines=("smoke", "late_return", "clean_low"),
        tags=("作息规律", "每周打扫", "早起学习", "健身", "咖啡续命"),
        prompts=("sleep_summary", "small_thing"),
    ),
)

# prompt key -> 文案池；生成时按确定性 RNG 取一条。
PROMPT_TEXT_POOL: Final[dict[str, tuple[str, ...]]] = {
    "weekend": (
        "周末我更愿意在图书馆待一天，晚上回来打两把游戏。",
        "周末一般睡到自然醒，下午去操场跑步，晚上和室友一起做饭。",
        "周末会约朋友去看展或爬山，回来早点洗澡休息。",
    ),
    "small_thing": (
        "关于我的一件小事：我习惯把第二天要穿的衣服提前放好。",
        "关于我的一件小事：每天必须喝一杯冰美式，不然整个人醒不过来。",
        "关于我的一件小事：睡前一定要把桌面收拾干净才睡得着。",
    ),
    "vibe": (
        "理想的寝室氛围是安静、干净、互相报备，晚上十一点后不外放。",
        "理想的寝室氛围是能一起吃饭聊天，也能各戴耳机互不打扰。",
        "理想的寝室氛围是公共区域轮流打扫，有事直接说，不冷战。",
    ),
    "cannot_accept": (
        "我最不能接受室友在室内吸烟，以及不打招呼带人回来过夜。",
        "我最不能接受室友凌晨外放声音，或者把公共区域弄得一团糟。",
        "我最不能接受室友未经允许动我的东西，也不提前说就带朋友回来。",
    ),
    "visitor_expect": (
        "如果室友带朋友回来，我希望提前半天说一声，尽量在公共区域。",
        "如果室友带朋友回来，我希望提前打个招呼，晚上十一点前结束。",
        "如果室友带朋友回来，我希望不要太频繁，也提前问一句是否方便。",
    ),
    "sleep_summary": (
        "用一句话介绍我的作息：十一点前睡、七点半起，周末会补觉。",
        "用一句话介绍我的作息：十二点左右睡，早上八点起，中午会午睡。",
        "用一句话介绍我的作息：习惯晚睡晚起，但尽量不吵到室友。",
    ),
}


def validate_archetypes() -> None:
    """校验原型与文案池落在问卷 v1 的合法集合内；不合规抛 ``ValueError``。

    供单测与 ``seed_bots`` 启动自检使用；本函数只读，不修改任何常量。
    """

    seen_red_lines: set[str] = set()
    for archetype in ARCHETYPES:
        if set(archetype.hard) != set(HARD_QUESTION_ORDER):
            raise ValueError(
                f"原型 {archetype.key} 的硬指标 key 与 HARD_QUESTION_ORDER 不一致"
            )
        for key in HARD_QUESTION_ORDER:
            value = archetype.hard[key]
            if value not in HARD_OPTION_MAP[key]:
                raise ValueError(
                    f"原型 {archetype.key} 的 {key}={value!r} 不是合法选项"
                )

        if set(archetype.soft) != set(SOFT_QUESTION_ORDER):
            raise ValueError(
                f"原型 {archetype.key} 的软指标 key 与 SOFT_QUESTION_ORDER 不一致"
            )
        for key in SOFT_QUESTION_ORDER:
            value = archetype.soft[key]
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"原型 {archetype.key} 的 {key} 必须是整数")
            if not SOFT_MIN <= value <= SOFT_MAX:
                raise ValueError(
                    f"原型 {archetype.key} 的 {key}={value} 超出 {SOFT_MIN}..{SOFT_MAX}"
                )

        red_lines = tuple(archetype.red_lines)
        if len(red_lines) > 3 or len(set(red_lines)) != len(red_lines):
            raise ValueError(f"原型 {archetype.key} 的红线必须 0–3 条且不重复")
        for red_line_id in red_lines:
            if red_line_id not in RED_LINE_ORDER:
                raise ValueError(f"原型 {archetype.key} 的红线 {red_line_id!r} 不合法")
        seen_red_lines.update(red_lines)

        tags = tuple(archetype.tags)
        if not 3 <= len(tags) <= 6 or len(set(tags)) != len(tags):
            raise ValueError(f"原型 {archetype.key} 的标签必须 3–6 个且不重复")
        for tag in tags:
            if tag not in TAG_SET:
                raise ValueError(f"原型 {archetype.key} 的标签 {tag!r} 不合法")

        prompts = tuple(archetype.prompts)
        if not 2 <= len(prompts) <= MAX_PROMPTS:
            raise ValueError(f"原型 {archetype.key} 的 prompt 必须 2–3 个")
        if len(set(prompts)) != len(prompts):
            raise ValueError(f"原型 {archetype.key} 的 prompt 不能重复")
        for prompt_key in prompts:
            if prompt_key not in PROMPT_ORDER:
                raise ValueError(
                    f"原型 {archetype.key} 的 prompt {prompt_key!r} 不合法"
                )

    if seen_red_lines != set(RED_LINE_ORDER):
        missing = sorted(set(RED_LINE_ORDER) - seen_red_lines)
        raise ValueError(f"6 套原型未覆盖全部红线：缺少 {missing}")

    if set(PROMPT_TEXT_POOL) != set(PROMPT_ORDER):
        raise ValueError("PROMPT_TEXT_POOL 的 key 与 PROMPT_ORDER 不一致")
    for prompt_key, texts in PROMPT_TEXT_POOL.items():
        if not texts:
            raise ValueError(f"prompt {prompt_key} 的文案池不能为空")
        for text in texts:
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"prompt {prompt_key} 的文案必须是非空字符串")
            if len(text) > PROMPT_MAX_LENGTH:
                raise ValueError(
                    f"prompt {prompt_key} 的文案超过 {PROMPT_MAX_LENGTH} 字：{text!r}"
                )
            if len(text.splitlines()) > PROMPT_MAX_LINES:
                raise ValueError(
                    f"prompt {prompt_key} 的文案超过 {PROMPT_MAX_LINES} 行：{text!r}"
                )


__all__ = [
    "ARCHETYPES",
    "PROMPT_TEXT_POOL",
    "Archetype",
    "validate_archetypes",
]

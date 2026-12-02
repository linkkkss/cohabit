"""Bot 可见性过滤（docs/待确认-Bot演示账号.md §4.8）。

``bot_enabled=False`` 的 Bot 在前端完全消失：不出现在匹配候选、房间广场、
公开用户/房间页，也不能被私聊、邀请或入寝；关闭只影响展示与可操作性，
不删除数据，也不改变 ``status``（避免触发 lifecycle 踢寝）。
"""

from __future__ import annotations

from typing import Any, TypeVar

from django.db.models import Q, QuerySet

_M = TypeVar("_M")

# is_bot=True 且 bot_enabled=False：所有面向前端的查询都应排除。
BOT_HIDDEN = Q(is_bot=True, bot_enabled=False)


def exclude_hidden_bots(queryset: QuerySet[_M], *, field: str = "") -> QuerySet[_M]:
    """排除关闭的 Bot；``field`` 支持关联字段前缀（如 ``"owner__"``）。"""
    if field:
        hidden = Q(**{f"{field}__is_bot": True, f"{field}__bot_enabled": False})
    else:
        hidden = BOT_HIDDEN
    return queryset.exclude(hidden)


def is_hidden_bot(user: Any) -> bool:
    """该用户是否是已关闭的 Bot（普通用户/匿名恒为 False）。"""
    if user is None:
        return False
    return bool(getattr(user, "is_bot", False)) and not bool(
        getattr(user, "bot_enabled", True)
    )


__all__ = ["BOT_HIDDEN", "exclude_hidden_bots", "is_hidden_bot"]

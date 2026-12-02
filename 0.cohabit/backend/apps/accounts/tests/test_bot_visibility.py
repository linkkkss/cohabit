"""Bot 可见性（v3 §4.8）：关闭的 Bot 在 7 个入口全部不可见。

覆盖：匹配候选/详情/评分、公开用户页、寝室广场/详情/公开页、组寝请求
创建与接受、入寝原语；同时验证已与 Bot 同寝的真实成员仍能查看寝室。
"""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.visibility import BOT_HIDDEN, exclude_hidden_bots, is_hidden_bot
from apps.catalog.models import College, Major
from apps.connections.services import create_request
from apps.rooms.exceptions import RoomNotFound
from apps.rooms.models import Room, RoomMember
from apps.rooms.services import join_room_for_confirm
from apps.rooms.tests.helpers import auth_client, make_room, open_window

pytestmark = pytest.mark.django_db


@pytest.fixture
def review_pair():
    """种子命令创建的两个 19/191 完整画像账号（FEMALE）。"""
    college = College.objects.create(code="19", name="化学化工学院", sort_order=19)
    Major.objects.create(
        code="191",
        name="化学工程与工艺",
        college=college,
        sort_order=1,
    )
    call_command("seed_review_pair", stdout=StringIO())
    return (
        User.objects.get(email="demo_hg_01@stu.edu.cn"),
        User.objects.get(email="demo_hg_02@stu.edu.cn"),
    )


def _enable_bot(user: User) -> User:
    user.is_bot = True
    user.bot_enabled = True
    user.save(update_fields=["is_bot", "bot_enabled", "updated_at"])
    return user


def _disable_bot(user: User) -> User:
    user.is_bot = True
    user.bot_enabled = False
    user.save(update_fields=["is_bot", "bot_enabled", "updated_at"])
    return user


def _assert_404(response, code: str) -> None:
    assert response.status_code == 404, response.content
    assert response.json()["code"] == code, response.content


def _make_bot_room(owner: User, **kwargs) -> Room:
    return make_room(
        owner,
        college="化学化工学院",
        college_code="19",
        major="化学工程与工艺",
        major_code="191",
        **kwargs,
    )


def test_hidden_bot_helper_handles_field_prefix(review_pair):
    viewer, bot = review_pair
    _disable_bot(bot)
    normal = viewer

    assert is_hidden_bot(bot) is True
    assert is_hidden_bot(normal) is False
    assert is_hidden_bot(None) is False
    assert BOT_HIDDEN is not None

    visible_uids = set(
        exclude_hidden_bots(User.objects.all()).values_list("uid", flat=True)
    )
    assert bot.uid not in visible_uids
    assert normal.uid in visible_uids

    room = _make_bot_room(bot)
    assert exclude_hidden_bots(Room.objects.all(), field="owner").count() == 0
    assert Room.objects.filter(pk=room.pk).exists()


def test_match_and_public_profile_hide_disabled_bot(review_pair):
    viewer, bot = review_pair
    _enable_bot(bot)
    client = auth_client(viewer)

    listing = client.get("/api/match")
    assert listing.status_code == 200
    assert bot.uid in [item["target"]["uid"] for item in listing.json()["results"]]
    assert client.get(f"/api/users/{bot.uid}").status_code == 200
    assert client.get(f"/api/match/{bot.uid}").status_code == 200
    assert client.post(f"/api/match/{bot.uid}/score").status_code == 200

    _disable_bot(bot)

    listing = client.get("/api/match")
    assert listing.status_code == 200
    assert bot.uid not in [item["target"]["uid"] for item in listing.json()["results"]]
    _assert_404(client.get(f"/api/users/{bot.uid}"), "PROFILE_NOT_FOUND")
    _assert_404(client.get(f"/api/match/{bot.uid}"), "PROFILE_NOT_FOUND")
    _assert_404(client.post(f"/api/match/{bot.uid}/score"), "PROFILE_NOT_FOUND")


def test_room_square_detail_and_public_page_hide_disabled_bot(review_pair):
    viewer, bot = review_pair
    _enable_bot(bot)
    room = _make_bot_room(bot, capacity=4)
    client = auth_client(viewer)

    square = client.get("/api/rooms")
    assert square.status_code == 200
    assert room.code in [item["code"] for item in square.json()["results"]]
    assert client.get(f"/api/rooms/{room.code}").status_code == 200
    assert APIClient().get(f"/api/public/rooms/{room.code}").status_code == 200

    _disable_bot(bot)

    square = client.get("/api/rooms")
    assert square.status_code == 200
    assert room.code not in [item["code"] for item in square.json()["results"]]
    _assert_404(client.get(f"/api/rooms/{room.code}"), "ROOM_NOT_FOUND")
    _assert_404(APIClient().get(f"/api/public/rooms/{room.code}"), "ROOM_NOT_FOUND")


def test_existing_member_still_sees_room_after_owner_bot_disabled(review_pair):
    viewer, bot = review_pair
    _enable_bot(bot)
    room = _make_bot_room(bot, members=(viewer,))
    _disable_bot(bot)

    response = auth_client(viewer).get(f"/api/rooms/{room.code}")
    assert response.status_code == 200
    assert response.json()["code"] == room.code
    # 关闭不删数据、不改 status（避免 lifecycle 踢寝）。
    assert Room.objects.filter(pk=room.pk).exists()
    bot.refresh_from_db()
    assert bot.status == User.Status.ACTIVE
    assert RoomMember.objects.filter(room=room, user=viewer).exists()


def test_connection_create_rejects_hidden_bot_target(review_pair):
    viewer, bot = review_pair
    _disable_bot(bot)
    open_window("化学化工学院")

    response = auth_client(viewer).post(
        "/api/connections",
        {"type": "INVITE", "target_uid": bot.uid, "capacity_pref": 4},
        format="json",
    )
    _assert_404(response, "USER_NOT_FOUND")


def test_connection_accept_rejects_request_from_hidden_bot(review_pair):
    viewer, bot = review_pair
    _enable_bot(bot)
    open_window("化学化工学院")
    row = create_request(
        bot,
        type="INVITE",
        target_uid=viewer.uid,
        capacity_pref=4,
    )
    _disable_bot(bot)

    response = auth_client(viewer).post(f"/api/connections/{row.pk}/accept")
    _assert_404(response, "USER_NOT_FOUND")


def test_join_primitive_rejects_hidden_bot_room(review_pair):
    viewer, bot = review_pair
    _enable_bot(bot)
    room = _make_bot_room(bot, capacity=4)
    open_window("化学化工学院")
    _disable_bot(bot)

    before = RoomMember.objects.filter(room=room).count()
    with pytest.raises(RoomNotFound) as excinfo:
        join_room_for_confirm(room, viewer)
    assert excinfo.value.status_code == 404
    assert RoomMember.objects.filter(room=room).count() == before

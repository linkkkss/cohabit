"""多流并行确认 + 成寝收口 + 在寝只读（方案 §4.2 B1–B3）。

覆盖：
* 同一发起人可同时与 3 个目标处于不同 OPEN 状态，互不影响；
* 任一请求成立后，其余在途全部 ``CANCELLED/AUTO_CANCELLED`` 并通知对方；
* 锁定集合遗漏的孤儿请求由 B1 兜底收口，且收口幂等、不重复通知；
* 两个请求并发确认只有一个成功，另一个 409 ``ALREADY_IN_ROOM``；
* 已在寝用户仍可 GET 匹配列表，但创建邀请返回 409 ``ALREADY_IN_ROOM``；
* confirm 返回 ``ALREADY_IN_ROOM`` 时附带当前寝室编号（B2）。
"""

from __future__ import annotations

import threading
from typing import Any

import pytest
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.adminops.models import AuditLog
from apps.connections import services
from apps.connections.models import ConnectionRequest
from apps.connections.views import _active_room_code
from apps.notifications.models import Notification
from apps.profiles.services import save_profile
from apps.profiles.tests.helpers import full_payload
from apps.rooms.models import Room, RoomMember

from .helpers import (
    auth_client,
    complete_profile,
    error_code,
    make_connection,
    make_room,
    make_user,
    open_window,
    pair,
)

OPEN = (
    ConnectionRequest.Status.PENDING,
    ConnectionRequest.Status.CONTACT_SHARED,
    ConnectionRequest.Status.CONFIRMING,
)


def _invite(client: APIClient, target: User) -> int:
    response = client.post(
        "/api/connections",
        {
            "type": ConnectionRequest.Type.INVITE,
            "target_uid": target.uid,
            "capacity_pref": 4,
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    return int(response.json()["id"])


def _accept(user: User, connection_id: int) -> None:
    response = auth_client(user).post(f"/api/connections/{connection_id}/accept")
    assert response.status_code == 200, response.content


def _auto_cancelled_notifications(user: User) -> list[Notification]:
    return [
        item
        for item in Notification.objects.filter(
            user=user, type=Notification.Type.SYSTEM
        )
        if item.payload.get("reason") == "AUTO_CANCELLED"
    ]


def _three_flow_setup() -> dict[str, Any]:
    """A 同时与 B/C/D 处于 PENDING / CONTACT_SHARED / CONFIRMING。"""
    initiator, pending_target = pair()
    shared_target = make_user(nickname="丙")
    confirming_target = make_user(nickname="丁")
    complete_profile(shared_target)
    complete_profile(confirming_target)
    open_window()

    client = auth_client(initiator)
    pending_pk = _invite(client, pending_target)
    shared_pk = _invite(client, shared_target)
    confirming_pk = _invite(client, confirming_target)
    # 在途 3 条（上限）后仍可把各自推进到不同状态。
    _accept(shared_target, shared_pk)
    _accept(confirming_target, confirming_pk)
    assert client.post(f"/api/connections/{confirming_pk}/confirm").status_code == 200
    return {
        "initiator": initiator,
        "pending_target": pending_target,
        "shared_target": shared_target,
        "confirming_target": confirming_target,
        "pending_pk": pending_pk,
        "shared_pk": shared_pk,
        "confirming_pk": confirming_pk,
    }


@pytest.mark.django_db
def test_same_initiator_runs_three_parallel_flows_independently():
    setup = _three_flow_setup()
    initiator = setup["initiator"]
    rows = {
        row.pk: row
        for row in ConnectionRequest.objects.filter(
            pk__in=[
                setup["pending_pk"],
                setup["shared_pk"],
                setup["confirming_pk"],
            ]
        )
    }
    assert {pk: row.status for pk, row in rows.items()} == {
        setup["pending_pk"]: ConnectionRequest.Status.PENDING,
        setup["shared_pk"]: ConnectionRequest.Status.CONTACT_SHARED,
        setup["confirming_pk"]: ConnectionRequest.Status.CONFIRMING,
    }
    # 三条各自指向不同目标、都未关闭，互不影响。
    assert len({row.target_id for row in rows.values()}) == 3
    assert all(row.initiator_id == initiator.pk for row in rows.values())
    assert all(row.close_reason == "" for row in rows.values())
    assert rows[setup["confirming_pk"]].initiator_confirm_at is not None
    assert rows[setup["pending_pk"]].initiator_confirm_at is None
    assert rows[setup["shared_pk"]].initiator_confirm_at is None
    assert ConnectionRequest.objects.filter(
        initiator=initiator, status__in=OPEN
    ).count() == 3

    listing = auth_client(initiator).get("/api/connections?box=sent")
    assert listing.status_code == 200
    assert listing.json()["count"] == 3


@pytest.mark.django_db
def test_establishing_one_flow_closes_all_others_with_notifications():
    setup = _three_flow_setup()
    initiator = setup["initiator"]

    response = auth_client(setup["confirming_target"]).post(
        f"/api/connections/{setup['confirming_pk']}/confirm"
    )
    assert response.status_code == 200, response.content
    room = Room.objects.get()
    assert response.json()["room"]["code"] == room.code

    confirmed = ConnectionRequest.objects.get(pk=setup["confirming_pk"])
    assert confirmed.status == ConnectionRequest.Status.CONFIRMED
    assert confirmed.room_id == room.pk

    for pk in (setup["pending_pk"], setup["shared_pk"]):
        closed = ConnectionRequest.objects.get(pk=pk)
        assert closed.status == ConnectionRequest.Status.CANCELLED
        assert closed.close_reason == ConnectionRequest.CloseReason.AUTO_CANCELLED
        assert closed.closed_by_id is None
        assert AuditLog.objects.filter(
            action="CONNECTION_AUTO_CANCELLED", target_id=pk
        ).count() == 1
    # 只有两条被收口，没有重复审计。
    assert AuditLog.objects.filter(action="CONNECTION_AUTO_CANCELLED").count() == 2

    # 对方（B、C）各收到一条「已加入其他寝室」；A 收到两条。
    for party, pk in (
        (setup["pending_target"], setup["pending_pk"]),
        (setup["shared_target"], setup["shared_pk"]),
    ):
        notes = _auto_cancelled_notifications(party)
        assert len(notes) == 1
        assert notes[0].payload["connection_id"] == pk
        assert notes[0].payload["room_code"] == room.code
        assert notes[0].title == "你已加入其他寝室"
    initiator_notes = _auto_cancelled_notifications(initiator)
    assert {note.payload["connection_id"] for note in initiator_notes} == {
        setup["pending_pk"],
        setup["shared_pk"],
    }

    # A、D 入住；B、C 未入住。
    assert RoomMember.objects.get(user=initiator).status == RoomMember.Status.ACTIVE
    assert RoomMember.objects.get(user=setup["confirming_target"]).status == (
        RoomMember.Status.ACTIVE
    )
    assert not RoomMember.objects.filter(user=setup["pending_target"]).exists()
    assert not RoomMember.objects.filter(user=setup["shared_target"]).exists()

    # 再次确认已成立请求不会重复收口/通知。
    again = auth_client(setup["confirming_target"]).post(
        f"/api/connections/{setup['confirming_pk']}/confirm"
    )
    assert again.status_code == 409
    assert AuditLog.objects.filter(action="CONNECTION_AUTO_CANCELLED").count() == 2


@pytest.mark.django_db
def test_establish_sweeps_orphan_open_requests_and_is_idempotent(monkeypatch):
    """B1：锁定集合遗漏的孤儿请求也要被收口；重复执行不重复通知。"""
    initiator, partner = pair()
    orphan_target = make_user(nickname="孤儿")
    complete_profile(orphan_target)
    open_window()

    main = make_connection(initiator=initiator, target=partner)
    _accept(partner, main.pk)
    assert auth_client(initiator).post(f"/api/connections/{main.pk}/confirm").status_code == 200
    orphan = make_connection(initiator=initiator, target=orphan_target)
    assert orphan.status == ConnectionRequest.Status.PENDING

    # 模拟并发窗口：成立分支只锁到主请求，孤儿不在 locked 集合里。
    monkeypatch.setattr(services, "_open_request_ids_for", lambda user_ids: [main.pk])
    response = auth_client(partner).post(f"/api/connections/{main.pk}/confirm")
    assert response.status_code == 200, response.content
    room = Room.objects.get()

    orphan.refresh_from_db()
    assert orphan.status == ConnectionRequest.Status.CANCELLED
    assert orphan.close_reason == ConnectionRequest.CloseReason.AUTO_CANCELLED
    assert len(_auto_cancelled_notifications(orphan_target)) == 1
    assert AuditLog.objects.filter(
        action="CONNECTION_AUTO_CANCELLED", target_id=orphan.pk
    ).count() == 1

    # 幂等：同一条不再重复关闭/通知，新孤儿只关一次。
    confirmed = ConnectionRequest.objects.get(pk=main.pk)
    assert services._close_orphan_open_requests({}, confirmed, room) == 0
    assert len(_auto_cancelled_notifications(orphan_target)) == 1

    late_target = make_user(nickname="迟到")
    complete_profile(late_target)
    late = make_connection(initiator=partner, target=late_target)
    assert services._close_orphan_open_requests({}, confirmed, room) == 1
    assert services._close_orphan_open_requests({}, confirmed, room) == 0
    late.refresh_from_db()
    assert late.status == ConnectionRequest.Status.CANCELLED
    assert len(_auto_cancelled_notifications(late_target)) == 1
    assert AuditLog.objects.filter(
        action="CONNECTION_AUTO_CANCELLED", target_id=late.pk
    ).count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_confirms_create_single_room():
    initiator, first = pair()
    open_window()
    second = make_user(nickname="乙")
    complete_profile(second)
    now = timezone.now()
    row_a = make_connection(
        initiator=initiator,
        target=first,
        status=ConnectionRequest.Status.CONFIRMING,
    )
    row_b = make_connection(
        initiator=initiator,
        target=second,
        status=ConnectionRequest.Status.CONFIRMING,
    )
    ConnectionRequest.objects.filter(pk__in=[row_a.pk, row_b.pk]).update(
        target_confirm_at=now
    )

    barrier = threading.Barrier(2)
    results: list[tuple[int, str]] = []
    lock = threading.Lock()

    def worker(connection_id: int) -> None:
        connections.close_all()
        client = APIClient()
        client.force_authenticate(initiator)
        barrier.wait()
        try:
            response = client.post(f"/api/connections/{connection_id}/confirm")
            with lock:
                results.append((response.status_code, error_code(response)))
        finally:
            connections.close_all()

    threads = [
        threading.Thread(target=worker, args=(row_a.pk,)),
        threading.Thread(target=worker, args=(row_b.pk,)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(status for status, _ in results) == [200, 409]
    assert next(code for status, code in results if status == 409) == "ALREADY_IN_ROOM"
    assert Room.objects.count() == 1
    rows = list(ConnectionRequest.objects.filter(pk__in=[row_a.pk, row_b.pk]))
    assert sum(1 for row in rows if row.status == "CONFIRMED") == 1
    assert sum(
        1
        for row in rows
        if row.status == "CANCELLED"
        and row.close_reason == ConnectionRequest.CloseReason.AUTO_CANCELLED
    ) == 1
    assert AuditLog.objects.filter(action="CONNECTION_CONFIRMED").count() == 1


@pytest.mark.django_db
def test_in_room_user_can_browse_matches_but_invite_returns_409():
    # 实际路由是 /api/match（config/urls.py 挂 apps.matching.urls），无 /api/matching。
    seeker = make_user(nickname="在寝用户")
    candidate = make_user(nickname="候选")
    for user in (seeker, candidate):
        save_profile(user, full_payload())
    open_window()
    room = make_room(seeker)
    client = auth_client(seeker)

    listing = client.get("/api/match/")
    assert listing.status_code == 200, listing.content
    payload = listing.json()
    assert payload["count"] == 1
    assert payload["results"][0]["target"]["uid"] == candidate.uid

    invite = client.post(
        "/api/connections",
        {
            "type": ConnectionRequest.Type.INVITE,
            "target_uid": candidate.uid,
            "capacity_pref": 4,
        },
        format="json",
    )
    assert invite.status_code == 409
    assert error_code(invite) == "ALREADY_IN_ROOM"
    assert ConnectionRequest.objects.filter(initiator=seeker).count() == 0
    assert room.code  # 只读浏览不影响既有寝室


@pytest.mark.django_db
def test_confirm_closed_request_without_room_keeps_request_closed():
    """收口后的确认仍按 REQUEST_CLOSED 报错；只有已入住者才升级为 ALREADY_IN_ROOM。"""
    initiator, target = pair()
    open_window()
    row = make_connection(
        initiator=initiator,
        target=target,
        status=ConnectionRequest.Status.CONTACT_SHARED,
    )
    ConnectionRequest.objects.filter(pk=row.pk).update(
        status=ConnectionRequest.Status.CANCELLED,
        close_reason=ConnectionRequest.CloseReason.AUTO_CANCELLED,
    )

    response = auth_client(initiator).post(f"/api/connections/{row.pk}/confirm")
    assert response.status_code == 409
    assert error_code(response) == "REQUEST_CLOSED"


@pytest.mark.django_db
def test_confirm_already_in_room_returns_current_room_code():
    """B2：confirm 返回 ALREADY_IN_ROOM 时附带 current_room_code。"""
    in_room, partner = pair()
    open_window()
    room = make_room(in_room)
    row = make_connection(
        initiator=in_room,
        target=partner,
        status=ConnectionRequest.Status.CONTACT_SHARED,
    )

    response = auth_client(in_room).post(f"/api/connections/{row.pk}/confirm")
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "ALREADY_IN_ROOM"
    assert body["current_room_code"] == room.code
    # 无 ACTIVE 寝室时取不到编号 -> 不附加该字段。
    assert _active_room_code(partner) == ""

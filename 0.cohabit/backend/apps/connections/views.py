"""connections API（docs/04 §4.4）。

* ``POST /api/connections`` 创建邀请/申请（组合规则由服务层判定）；
* ``GET /api/connections`` 参与者列表，``role``/``box`` 兼容 ``inbox|sent``；
* ``GET /api/connections/:id`` 详情，contact 仅在解锁状态返回；
* ``accept/decline/cancel/confirm`` 四个动作全部 200 + ConnectionDetail；
* 非参与者或不存在的请求统一 404 ``CONNECTION_NOT_FOUND``。
"""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.exceptions import accounts_exception_handler
from apps.accounts.permissions import IsStudentOrReadOnly
from apps.rooms.models import RoomMember
from apps.rooms.serializers import room_summary
from config.api import StandardPagination

from . import services
from .exceptions import AlreadyInRoom
from .models import ConnectionRequest
from .serializers import (
    ConnectionCreateSerializer,
    connection_detail,
    connection_summary,
    parse_statuses,
)

_REQUEST_ID_MAX_LENGTH = 64


class ConnectionAPIView(APIView):
    """connections 视图基类：统一鉴权与错误信封。"""

    permission_classes = [IsAuthenticated, IsStudentOrReadOnly]

    def get_exception_handler(self) -> Any:
        return accounts_exception_handler


def _request_id(request: Request) -> str:
    raw = request.headers.get("X-Request-Id", "") or ""
    return str(raw)[:_REQUEST_ID_MAX_LENGTH]


def _reload(request: Request, connection_id: int) -> ConnectionRequest:
    return services.get_request(request.user, connection_id)


def _active_room_code(user: Any) -> str:
    """当前用户 ACTIVE 寝室编号；没有则返回空串（B2 409 语义）。"""
    membership = (
        RoomMember.objects.filter(user=user, status=RoomMember.Status.ACTIVE)
        .select_related("room")
        .first()
    )
    return membership.room.code if membership is not None else ""


class ConnectionCollectionView(ConnectionAPIView):
    """``/api/connections``：GET 列表，POST 创建 INVITE/APPLY。"""

    def get(self, request: Request) -> Response:
        params = request.query_params
        box = params.get("box") or params.get("role") or "inbox"
        statuses = parse_statuses(
            list(params.getlist("status")) + list(params.getlist("status[]"))
        )
        queryset = services.list_requests(request.user, box=box, statuses=statuses)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        data = [connection_summary(row, request.user) for row in page]
        return paginator.get_paginated_response(data)

    def post(self, request: Request) -> Response:
        serializer = ConnectionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        row = services.create_request(
            request.user,
            type=data.get("type"),
            target_uid=data.get("target_uid"),
            room_id=data.get("room_id"),
            capacity_pref=data.get("capacity_pref"),
            message=data.get("message") or "",
            request_id=_request_id(request),
        )
        detail = connection_detail(_reload(request, row.pk), request.user)
        return Response(detail, status=status.HTTP_201_CREATED)


class ConnectionDetailView(ConnectionAPIView):
    """``GET /api/connections/:id``：参与者可见，否则 404。"""

    def get(self, request: Request, connection_id: int) -> Response:
        row = _reload(request, connection_id)
        return Response(connection_detail(row, request.user))


class ConnectionAcceptView(ConnectionAPIView):
    """``POST /api/connections/:id/accept``：目标接受，返回 contact。"""

    def post(self, request: Request, connection_id: int) -> Response:
        row = services.accept_request(
            request.user,
            connection_id,
            request_id=_request_id(request),
        )
        return Response(
            connection_detail(_reload(request, row.pk), request.user),
            status=status.HTTP_200_OK,
        )


class ConnectionDeclineView(ConnectionAPIView):
    """``POST /api/connections/:id/decline``：目标拒绝。"""

    def post(self, request: Request, connection_id: int) -> Response:
        row = services.decline_request(
            request.user,
            connection_id,
            request_id=_request_id(request),
        )
        return Response(
            connection_detail(_reload(request, row.pk), request.user),
            status=status.HTTP_200_OK,
        )


class ConnectionCancelView(ConnectionAPIView):
    """``POST /api/connections/:id/cancel``：撤回 / 结束了解。"""

    def post(self, request: Request, connection_id: int) -> Response:
        row = services.cancel_request(
            request.user,
            connection_id,
            request_id=_request_id(request),
        )
        return Response(
            connection_detail(_reload(request, row.pk), request.user),
            status=status.HTTP_200_OK,
        )


class ConnectionConfirmView(ConnectionAPIView):
    """``POST /api/connections/:id/confirm``：两步确认（第一步 CONFIRMING）。"""

    def post(self, request: Request, connection_id: int) -> Response:
        try:
            _, row, room = services.confirm_request(
                request.user,
                connection_id,
                request_id=_request_id(request),
            )
        except AlreadyInRoom as exc:
            payload: dict[str, Any] = {
                "code": exc.error_code,
                "message": exc.error_message,
                "detail": exc.error_detail,
            }
            room_code = _active_room_code(request.user)
            if room_code:
                payload["current_room_code"] = room_code
            return Response(payload, status=exc.status_code)
        payload = connection_detail(_reload(request, row.pk), request.user)
        if room is not None:
            payload["room"] = room_summary(room, request.user)
        return Response(payload, status=status.HTTP_200_OK)


class ConnectionPreApproveView(ConnectionAPIView):
    """``POST /api/connections/:id/pre-approve``：发起人先确认（docs/02 §3.5.5）。

    幂等：重复调用只返回当前详情，不会重复写审计。对方随后点“同意”时，
    ``accept`` 会直接成立组寝，双方不必同时在线。
    """

    def post(self, request: Request, connection_id: int) -> Response:
        row = services.pre_approve_request(
            request.user,
            connection_id,
            request_id=_request_id(request),
        )
        return Response(
            connection_detail(_reload(request, row.pk), request.user),
            status=status.HTTP_200_OK,
        )

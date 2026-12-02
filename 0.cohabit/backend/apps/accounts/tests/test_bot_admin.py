"""T5/T9 Bot 账号管理页（docs/待确认-Bot演示账号 §4.7）。

覆盖：

* 列表只含 ``is_bot=True`` 的账号，真人不出现在列表/搜索/导出里；
* 新增与物理删除被禁用（403）；
* 单行开关（``list_editable``）保存生效并写 ``BOT_TOGGLED`` 审计；
* 一键开关 ``toggle-all/`` 只影响 Bot、要求 POST + CSRF + change 权限，并写 ``BOT_TOGGLE_ALL``；
* 批量动作「启用/停用所选 Bot」生效并留痕；
* 导出沿用用户白名单列并追加 ``is_bot`` / ``bot_enabled``；
* T9：账号-用户页不再展示 Bot（列表/详情/导出/禁用动作），Bot 只在 Bot 页管理。
"""

from __future__ import annotations

import pytest
from django.contrib import admin as django_admin
from django.test import Client, RequestFactory
from django.urls import reverse

from apps.accounts.admin import BotAccountAdmin, UserAdmin
from apps.accounts.models import BotAccount, User
from apps.adminops.models import AuditLog

pytestmark = pytest.mark.django_db

PASSWORD = "Xk9#mQ2!zR7"
CHANGELIST_URL = reverse("admin:accounts_botaccount_changelist")
TOGGLE_ALL_URL = reverse("admin:accounts_botaccount_toggle_all")

BOT_LIST_COLUMNS = (
    "uid",
    "email",
    "nickname",
    "gender",
    "college_code",
    "major_code",
    "bot_enabled",
    "status",
    "is_active",
    "created_at",
)


@pytest.fixture
def admin_client(client):
    admin_user = User.objects.create_superuser(
        email="bot-admin@stu.edu.cn", password=PASSWORD, nickname="Bot 运营"
    )
    client.force_login(admin_user)
    return client, admin_user


def make_bot(
    index: int,
    *,
    gender: str = User.Gender.MALE,
    bot_enabled: bool = True,
    **extra,
) -> User:
    """创建 1 个 Bot：UID/邮箱用 T2 生成器的规则，避免与真人 UID 语义混淆。"""
    from apps.core.bots.generator import bot_uid

    values = {
        "uid": bot_uid(index, gender, 1),
        "nickname": f"Bot{index:03d}",
        "gender": gender,
        "grade": 2026,
        "college": "计算机科学与工程学院",
        "college_code": "09",
        "major": "计算机科学与技术",
        "major_code": "090",
        "is_bot": True,
        "bot_enabled": bot_enabled,
        "status": User.Status.ACTIVE,
    }
    values.update(extra)
    return User.objects.create_user(
        email=f"bot{index:03d}@stu.edu.cn", password=PASSWORD, **values
    )


def make_real_user(
    *,
    email: str = "real-student@stu.edu.cn",
    uid: str = "9000000001",
    nickname: str = "真人同学",
) -> User:
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        uid=uid,
        nickname=nickname,
        gender=User.Gender.FEMALE,
        grade=2025,
        college="计算机科学与工程学院",
        college_code="09",
        major="计算机科学与技术",
        major_code="090",
    )


def test_bot_changelist_renders_only_bots_and_toggle_toolbar(admin_client):
    client, _admin_user = admin_client
    bot = make_bot(1)
    real = make_real_user()

    response = client.get(CHANGELIST_URL)

    assert response.status_code == 200
    assert "admin/accounts/botaccount/change_list.html" in [
        template.name for template in response.templates if template.name
    ]
    content = response.content.decode()
    assert bot.uid in content
    assert bot.email in content
    assert real.email not in content
    assert real.uid not in content

    changelist = response.context["cl"]
    assert [obj.pk for obj in changelist.result_list] == [bot.pk]
    assert changelist.result_count == 1
    # 页头工具栏来自我们的小模板片段，且提交到自定义 POST 端点。
    assert "全部启用" in content
    assert "全部停用" in content
    assert TOGGLE_ALL_URL in content


def test_bot_changelist_search_never_returns_real_users(admin_client):
    client, _admin_user = admin_client
    bot = make_bot(1)
    real = make_real_user(email="search-me@stu.edu.cn", nickname="搜不到我")

    # 搜 Bot 正常命中。
    hit = client.get(CHANGELIST_URL, {"q": bot.email})
    assert hit.status_code == 200
    assert [obj.pk for obj in hit.context["cl"].result_list] == [bot.pk]

    # 搜真人的邮箱、昵称、UID 均查不到（get_queryset 强制 is_bot=True）。
    for query in ("search-me@stu.edu.cn", "搜不到我", real.uid):
        response = client.get(CHANGELIST_URL, {"q": query})
        assert response.status_code == 200
        changelist = response.context["cl"]
        assert changelist.result_count == 0
        assert list(changelist.result_list) == []


def test_bot_admin_disables_add_and_physical_delete(admin_client):
    client, _admin_user = admin_client
    bot = make_bot(1)

    assert client.get(reverse("admin:accounts_botaccount_add")).status_code == 403
    assert (
        client.get(reverse("admin:accounts_botaccount_delete", args=[bot.pk])).status_code
        == 403
    )

    # Bot 的详情页仍可打开（只允许在详情页/列表里改开关，不允许增删）。
    change_response = client.get(
        reverse("admin:accounts_botaccount_change", args=[bot.pk])
    )
    assert change_response.status_code == 200
    assert "Bot 可见" in change_response.content.decode()


def test_bot_admin_configuration_matches_user_page(admin_client):
    model_admin = django_admin.site._registry[BotAccount]
    assert isinstance(model_admin, BotAccountAdmin)
    assert model_admin.list_editable == ("bot_enabled",)
    assert model_admin.ordering == ("uid",)
    assert model_admin.search_fields == UserAdmin.search_fields
    assert model_admin.change_list_template == "admin/accounts/botaccount/change_list.html"
    for column in BOT_LIST_COLUMNS:
        assert column in model_admin.list_display
    for column in ("bot_enabled", "college_code", "major_code", "gender"):
        assert column in model_admin.list_filter


def test_toggle_all_url_is_mounted_under_botaccount_admin():
    # docs/待确认-Bot演示账号 §4.7 约定的一键开关路径。
    assert TOGGLE_ALL_URL == "/admin/accounts/botaccount/toggle-all/"


def test_single_row_toggle_saves_and_writes_audit(admin_client):
    client, admin_user = admin_client
    bot = make_bot(1)
    assert bot.bot_enabled is True

    response = client.post(
        CHANGELIST_URL,
        {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(bot.pk),
            # 不勾选 form-0-bot_enabled 即关闭开关
            "_save": "保存",
        },
    )

    assert response.status_code == 302
    bot.refresh_from_db()
    assert bot.bot_enabled is False
    audit = AuditLog.objects.get(action="BOT_TOGGLED", target_id=bot.pk)
    assert audit.actor_id == admin_user.pk
    assert audit.target_type == AuditLog.TargetType.USER
    assert audit.meta["model"] == "BotAccount"
    assert audit.meta["enabled"] is False


def test_crafted_list_editable_post_cannot_toggle_real_users(admin_client):
    client, _admin_user = admin_client
    real = make_real_user()

    response = client.post(
        CHANGELIST_URL,
        {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(real.pk),
            "form-0-bot_enabled": "on",
            "_save": "保存",
        },
    )

    # Django 明确拒绝 list_editable 通过伪造 id 新增对象；真人的行根本进不了
    # BotAccountAdmin.get_queryset 过滤后的 formset。
    assert response.status_code == 400
    real.refresh_from_db()
    assert real.is_bot is False
    assert real.bot_enabled is True
    assert AuditLog.objects.filter(action="BOT_TOGGLED").count() == 0


def test_toggle_all_only_touches_bots_and_writes_audit(admin_client):
    client, admin_user = admin_client
    male_bot = make_bot(1)
    female_bot = make_bot(2, gender=User.Gender.FEMALE)
    real = make_real_user()

    response = client.post(TOGGLE_ALL_URL, {"enabled": "false"})

    assert response.status_code == 302
    assert BotAccount.objects.filter(is_bot=True, bot_enabled=True).count() == 0
    for bot in (male_bot, female_bot):
        bot.refresh_from_db()
        assert bot.bot_enabled is False
    real.refresh_from_db()
    assert real.bot_enabled is True  # 真人的字段语义不受 Bot 开关影响

    audit = AuditLog.objects.get(action="BOT_TOGGLE_ALL", actor_id=admin_user.pk)
    assert audit.target_type == AuditLog.TargetType.USER
    assert audit.meta == {
        "model": "BotAccount",
        "scope": "all",
        "enabled": False,
        "count": 2,
    }

    response = client.post(TOGGLE_ALL_URL, {"enabled": "true"})

    assert response.status_code == 302
    assert BotAccount.objects.filter(is_bot=True, bot_enabled=False).count() == 0
    assert AuditLog.objects.filter(
        action="BOT_TOGGLE_ALL", meta__enabled=True
    ).count() == 1


def test_toggle_all_rejects_get_bad_param_and_missing_csrf(admin_client):
    client, admin_user = admin_client
    make_bot(1)

    assert client.get(TOGGLE_ALL_URL).status_code == 405
    assert client.post(TOGGLE_ALL_URL, {"enabled": "maybe"}).status_code == 400

    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.force_login(admin_user)
    response = csrf_client.post(TOGGLE_ALL_URL, {"enabled": "false"})
    assert response.status_code == 403
    # CSRF 拒绝时不得落库
    assert BotAccount.objects.filter(is_bot=True, bot_enabled=False).count() == 0


def test_toggle_all_requires_change_permission(admin_client):
    client, _admin_user = admin_client
    make_bot(1)
    staff = User.objects.create_user(
        email="bot-viewer@stu.edu.cn",
        password=PASSWORD,
        uid="9000000002",
        nickname="只读运营",
        is_staff=True,
    )

    client.force_login(staff)

    assert client.get(CHANGELIST_URL).status_code == 403
    assert client.post(TOGGLE_ALL_URL, {"enabled": "false"}).status_code == 403
    assert BotAccount.objects.filter(is_bot=True, bot_enabled=False).count() == 0


def test_bulk_actions_toggle_selected_bots_and_write_audit(admin_client):
    client, admin_user = admin_client
    selected = make_bot(1)
    untouched = make_bot(2, gender=User.Gender.FEMALE)

    response = client.post(
        CHANGELIST_URL,
        {
            "action": "disable_bots",
            "_selected_action": [str(selected.pk)],
            "index": "0",
        },
    )

    assert response.status_code == 302
    selected.refresh_from_db()
    untouched.refresh_from_db()
    assert selected.bot_enabled is False
    assert untouched.bot_enabled is True
    audit = AuditLog.objects.get(action="BOT_BULK_DISABLED", actor_id=admin_user.pk)
    assert audit.meta["scope"] == "selected"
    assert audit.meta["count"] == 1

    response = client.post(
        CHANGELIST_URL,
        {
            "action": "enable_bots",
            "_selected_action": [str(selected.pk)],
            "index": "0",
        },
    )

    assert response.status_code == 302
    selected.refresh_from_db()
    assert selected.bot_enabled is True
    assert AuditLog.objects.filter(action="BOT_BULK_ENABLED", meta__count=1).exists()


def test_bot_export_appends_flag_columns_and_stays_within_whitelist(admin_client):
    client, _admin_user = admin_client
    bot = make_bot(1)
    real = make_real_user()

    response = client.post(
        CHANGELIST_URL,
        {
            "action": "export_users_csv",
            "_selected_action": [str(bot.pk), str(real.pk)],
            "index": "0",
        },
    )

    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv; charset=utf-8"
    assert "bots.csv" in response["Content-Disposition"]
    body = response.content.decode("utf-8-sig")
    header = body.splitlines()[0].split(",")
    assert header[-2:] == ["is_bot", "bot_enabled"]
    assert "email" not in header
    assert "password" not in header
    assert bot.uid in body
    assert real.uid not in body  # 真人不进 Bot 导出
    audit = AuditLog.objects.get(action="AUDIT_EXPORTED")
    assert audit.meta["model"] == "BotAccount"
    assert audit.meta["columns"] == list(header)


# ---------------------------------------------------------------------------
# T9：账号-用户页不显示 Bot（Bot 账号管理全部在 Bot 界面里）
# ---------------------------------------------------------------------------

USER_CHANGELIST_URL = reverse("admin:accounts_user_changelist")


def test_user_changelist_excludes_bots(admin_client):
    client, _admin_user = admin_client
    real_1 = make_real_user()
    real_2 = make_real_user(
        email="real-2@stu.edu.cn", uid="9000000002", nickname="真人二号"
    )
    bot_male = make_bot(1)
    bot_female = make_bot(2, gender=User.Gender.FEMALE)

    response = client.get(USER_CHANGELIST_URL)

    assert response.status_code == 200
    changelist = response.context["cl"]
    # admin_client 的运营账号本身也是真人，应和 2 个真人一起出现；4 个 Bot 一个都不出现。
    expected_real_pks = list(
        User.objects.filter(is_bot=False).order_by("pk").values_list("pk", flat=True)
    )
    assert sorted(expected_real_pks) == sorted(
        [real_1.pk, real_2.pk, _admin_user.pk]
    )
    assert changelist.result_count == len(expected_real_pks)
    assert sorted(obj.pk for obj in changelist.result_list) == sorted(expected_real_pks)
    content = response.content.decode()
    for bot in (bot_male, bot_female):
        # Bot 的 UID / 邮箱 / 昵称都不应出现在用户页（列表、筛选、统计都不含 Bot）。
        assert bot.uid not in content
        assert bot.email not in content
        assert bot.nickname not in content
    assert real_1.email in content
    assert real_2.email in content


def test_user_changelist_search_does_not_find_bots(admin_client):
    client, _admin_user = admin_client
    bot = make_bot(1)
    make_real_user()

    for query in (bot.uid, bot.email, bot.nickname):
        response = client.get(USER_CHANGELIST_URL, {"q": query})
        assert response.status_code == 200
        assert response.context["cl"].result_count == 0


def test_user_admin_does_not_serve_bot_detail(admin_client):
    client, admin_user = admin_client
    bot = make_bot(1)
    model_admin = django_admin.site._registry[User]

    # 用户页 queryset 已排除 Bot：后台取对象时按“对象不存在”处理。
    request = RequestFactory().get("/admin/accounts/user/")
    request.user = admin_user
    assert model_admin.get_object(request, str(bot.pk)) is None

    # Django 5.2 对“不在 get_queryset 里的对象”统一返回 302 回后台首页 + WARNING 提示
    # （_get_obj_does_not_exist_redirect），不会渲染编辑表单；关键是 Bot 数据绝不出现。
    response = client.get(reverse("admin:accounts_user_change", args=[bot.pk]))
    assert response.status_code == 302
    assert response["Location"] == reverse("admin:index")
    assert bot.email not in response.content.decode()

    # Bot 自己的详情页仍然正常。
    assert (
        client.get(
            reverse("admin:accounts_botaccount_change", args=[bot.pk])
        ).status_code
        == 200
    )


def test_user_export_action_exports_only_real_users(admin_client):
    client, _admin_user = admin_client
    real = make_real_user()
    bot = make_bot(1)

    response = client.post(
        USER_CHANGELIST_URL,
        {
            "action": "export_users_csv",
            "_selected_action": [str(real.pk), str(bot.pk)],
            "index": "0",
        },
    )

    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv; charset=utf-8"
    assert "users.csv" in response["Content-Disposition"]
    body = response.content.decode("utf-8-sig")
    lines = body.splitlines()
    assert len(lines) == 2  # 表头 + 1 个真人
    assert real.uid in body
    assert bot.uid not in body
    audit = AuditLog.objects.get(action="AUDIT_EXPORTED")
    assert audit.meta["model"] == "User"
    assert audit.meta["count"] == 1


def test_user_disable_action_skips_bots(admin_client):
    client, _admin_user = admin_client
    real = make_real_user()
    bot = make_bot(1)

    response = client.post(
        USER_CHANGELIST_URL,
        {
            "action": "disable_users",
            "_selected_action": [str(real.pk), str(bot.pk)],
            "index": "0",
        },
    )

    assert response.status_code == 302
    real.refresh_from_db()
    bot.refresh_from_db()
    assert real.status == User.Status.DISABLED
    assert real.is_active is False
    assert bot.status == User.Status.ACTIVE
    assert bot.is_active is True
    assert bot.bot_enabled is True


def test_bot_changelist_still_lists_every_bot(admin_client):
    client, _admin_user = admin_client
    bots = [make_bot(index) for index in range(1, 6)]
    real = make_real_user()

    response = client.get(CHANGELIST_URL)

    assert response.status_code == 200
    changelist = response.context["cl"]
    assert changelist.result_count == len(bots)
    assert sorted(obj.pk for obj in changelist.result_list) == sorted(
        bot.pk for bot in bots
    )
    assert real.uid not in response.content.decode()


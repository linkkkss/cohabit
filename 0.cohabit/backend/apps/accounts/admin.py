"""Django Admin 注册：自定义用户与邀请码（docs/03 §1.3.1、§1.3.4）。"""

from __future__ import annotations

import csv

from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm as BaseUserChangeForm
from django.contrib.auth.forms import UserCreationForm as BaseUserCreationForm
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect
from django.urls import path, reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.audit import write_audit

from . import lifecycle
from .models import BotAccount, ContactInfo, InviteCode, User, generate_invite_code

# 导出白名单：不含 email / password / 联系方式（docs/06 FA-08、S-03）。
USER_EXPORT_COLUMNS = (
    "uid",
    "nickname",
    "gender",
    "grade",
    "college",
    "college_code",
    "major",
    "major_code",
    "role",
    "status",
    "is_staff",
    "is_active",
    "created_at",
)

# Bot 导出沿用用户白名单列，末尾追加 Bot 专属的两个布尔列（docs/待确认-Bot演示账号 §4.7）。
BOT_EXPORT_COLUMNS = (*USER_EXPORT_COLUMNS, "is_bot", "bot_enabled")

# 导出时需要用 get_*_display() 的枚举列（其余列直接取字段值）。
_USER_EXPORT_DISPLAY_GETTERS = {
    "gender": "get_gender_display",
    "role": "get_role_display",
    "status": "get_status_display",
}


def _csv_response(filename: str, header: tuple[str, ...], rows) -> HttpResponse:
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # Excel 中文兼容
    writer = csv.writer(response)
    writer.writerow(header)
    writer.writerows(rows)
    return response


def _request_id(request) -> str:
    value = request.headers.get("X-Request-Id") or request.META.get("HTTP_X_REQUEST_ID")
    return str(value or "")[:64]


def _user_export_rows(users, columns: tuple[str, ...]):
    """按白名单列把用户/Bot queryset 转成 CSV 行；枚举列取 ``get_*_display()`` 文案。"""
    for user in users:
        row = []
        for column in columns:
            getter = _USER_EXPORT_DISPLAY_GETTERS.get(column)
            if getter is not None:
                row.append(getattr(user, getter)())
            elif column == "created_at":
                row.append(user.created_at.isoformat() if user.created_at else "")
            else:
                row.append(getattr(user, column))
        yield tuple(row)


def _export_users_csv(
    request,
    queryset,
    *,
    columns: tuple[str, ...],
    filename: str,
    model_name: str,
) -> HttpResponse:
    """用户页与 Bot 页共用的 CSV 导出：同一套白名单列 + 同一条 ``AUDIT_EXPORTED`` 审计。"""
    users = queryset.order_by("pk")
    rows = _user_export_rows(users.iterator(), columns)
    write_audit(
        "AUDIT_EXPORTED",
        "user",
        None,
        actor=request.user,
        meta={"model": model_name, "count": users.count(), "columns": list(columns)},
        request_id=_request_id(request),
    )
    return _csv_response(filename, columns, rows)


class UserCreationForm(BaseUserCreationForm):
    """后台新增用户：email 作为登录名，UID 由服务端生成。"""

    class Meta(BaseUserCreationForm.Meta):
        model = User
        fields = (
            "email",
            "nickname",
            "gender",
            "grade",
            "college",
            "college_code",
            "major",
            "major_code",
            "role",
            "status",
            "is_staff",
            "is_active",
        )


class UserChangeForm(BaseUserChangeForm):
    """后台编辑用户：密码仅展示哈希，UID 只读。"""

    class Meta(BaseUserChangeForm.Meta):
        model = User
        fields = "__all__"


class InviteCodeAdminForm(forms.ModelForm):
    """邀请码表单：code 留空时自动生成不冲突的去混淆码。"""

    code = forms.CharField(
        label="邀请码",
        required=False,
        max_length=12,
        help_text="留空自动生成 10 位邀请码；内测码可直接填 COHAB2026",
    )

    class Meta:
        model = InviteCode
        fields = "__all__"

    def clean_code(self) -> str:
        code = str(self.cleaned_data.get("code") or "").strip().upper()
        if code:
            return code
        for _ in range(10):
            candidate = generate_invite_code()
            if not InviteCode.objects.filter(code=candidate).exists():
                return candidate
        raise forms.ValidationError("邀请码自动生成冲突，请重试")


@admin.register(InviteCode)
class InviteCodeAdmin(admin.ModelAdmin):
    form = InviteCodeAdminForm
    list_display = (
        "code",
        "note",
        "max_uses",
        "used_count",
        "remaining_uses",
        "expires_at",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active",)
    search_fields = ("code", "note")
    ordering = ("-created_at",)
    readonly_fields = ("used_count", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("code", "note", "is_active")}),
        ("使用限制", {"fields": ("max_uses", "used_count", "expires_at")}),
        ("审计", {"fields": ("created_by", "created_at", "updated_at")}),
    )
    actions = ("enable_codes", "disable_codes")

    @admin.display(description="剩余次数")
    def remaining_uses(self, obj: InviteCode) -> str | int:
        if obj.max_uses == 0:
            return "不限"
        return max(obj.max_uses - obj.used_count, 0)

    def save_model(self, request, obj: InviteCode, form, change: bool) -> None:
        if not change and obj.created_by_id is None:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="启用所选邀请码")
    def enable_codes(self, request, queryset):
        updated = queryset.update(is_active=True, updated_at=timezone.now())
        self.message_user(request, f"已启用 {updated} 个邀请码")

    @admin.action(description="停用所选邀请码")
    def disable_codes(self, request, queryset):
        updated = queryset.update(is_active=False, updated_at=timezone.now())
        self.message_user(request, f"已停用 {updated} 个邀请码")


@admin.register(ContactInfo)
class ContactInfoAdmin(admin.ModelAdmin):
    """联系方式只读：Admin 不展开明文敏感值（docs/03 §1.3.2）。"""

    list_display = ("user", "has_qq", "has_wechat", "has_phone", "updated_at")
    list_filter = ("show_qq", "show_wechat", "show_phone")
    search_fields = ("user__uid", "user__email", "user__nickname")
    ordering = ("-updated_at",)
    readonly_fields = (
        "user",
        "qq",
        "wechat",
        "phone",
        "show_qq",
        "show_wechat",
        "show_phone",
        "created_at",
        "updated_at",
    )

    @admin.display(boolean=True, description="已填 QQ")
    def has_qq(self, obj: ContactInfo) -> bool:
        return bool(obj.qq)

    @admin.display(boolean=True, description="已填微信")
    def has_wechat(self, obj: ContactInfo) -> bool:
        return bool(obj.wechat)

    @admin.display(boolean=True, description="已填手机")
    def has_phone(self, obj: ContactInfo) -> bool:
        return bool(obj.phone)

    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm

    list_display = (
        "uid",
        "email",
        "nickname",
        "role",
        "status",
        "college",
        "college_code",
        "major_code",
        "gender",
        "grade",
        "is_staff",
        "is_active",
        "created_at",
    )
    list_filter = (
        "role",
        "status",
        "gender",
        "college",
        "college_code",
        "major_code",
        "is_staff",
        "is_active",
    )
    search_fields = (
        "uid",
        "email",
        "nickname",
        "college",
        "college_code",
        "major",
        "major_code",
    )
    ordering = ("-created_at",)
    readonly_fields = ("uid", "last_login", "created_at", "updated_at")
    filter_horizontal = ("groups", "user_permissions")
    actions = ("disable_users", "export_users_csv")

    #: 用户页默认只展示真人，Bot 账号统一到「Bot 账号」页管理。
    #: 过滤放在 get_queryset 里并按类属性开关，子类覆盖 include_bots=True 即可拿回 Bot，
    #: 不会因为父类写死 exclude 而让 Bot 页变空。
    include_bots = False

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if not self.include_bots:
            qs = qs.exclude(is_bot=True)
        return qs

    def get_readonly_fields(self, request, obj=None):
        """编辑页只读展示年级与目录 code；已有账号在学生端和后台编辑表单都不提供修改入口。

        新增页保持可填：管理员建号时仍可直接指定学院/专业 code（admin 不参与匹配，
        允许留空）；已有账号的 grade/college_code/major_code 是注册时落库的快照，
        避免后台误改造成名称与 code 不一致；确需纠错时用 shell/数据修复处理。
        """
        if obj is None:
            return self.readonly_fields
        return ("grade", "college_code", "major_code", *self.readonly_fields)

    fieldsets = (
        (None, {"fields": ("uid", "email", "password")}),
        (
            "个人信息",
            {
                "fields": (
                    "nickname",
                    "gender",
                    "grade",
                    "college",
                    "college_code",
                    "major",
                    "major_code",
                )
            },
        ),
        ("角色与状态", {"fields": ("role", "status", "is_staff", "is_active", "is_superuser")}),
        ("权限", {"fields": ("groups", "user_permissions")}),
        ("时间", {"fields": ("last_login", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "nickname",
                    "gender",
                    "grade",
                    "college",
                    "college_code",
                    "major",
                    "major_code",
                    "role",
                    "status",
                    "is_staff",
                    "is_active",
                    "password1",
                    "password2",
                ),
            },
        ),
    )

    @admin.action(description="禁用所选用户（级联清理在途请求/寝室）")
    def disable_users(self, request, queryset):
        # 动作 queryset 来自 changelist 的 get_queryset（已排除 Bot），这里再兜底一次，
        # 避免外部直接调用时误停 Bot。
        queryset = queryset.exclude(is_bot=True)
        disabled = 0
        skipped = 0
        for user in queryset.select_related("contact_info").order_by("pk"):
            if user.pk == getattr(request.user, "pk", None):
                skipped += 1
                self.message_user(request, "不能禁用当前登录账号。", messages.ERROR)
                continue
            if user.status == User.Status.DISABLED and not user.is_active:
                skipped += 1
                continue
            try:
                lifecycle.disable_account(
                    user,
                    actor=request.user,
                    request_id=_request_id(request),
                )
            except Exception as exc:  # noqa: BLE001 - 后台批量动作逐条报告失败
                self.message_user(
                    request,
                    f"用户 {user.uid} 禁用失败：{exc}",
                    messages.ERROR,
                )
                continue
            disabled += 1
        if disabled:
            self.message_user(request, f"已禁用 {disabled} 个账号（已级联清理）。")
        elif not skipped:
            self.message_user(request, "没有可禁用的账号。", messages.WARNING)
        elif skipped:
            self.message_user(request, f"跳过 {skipped} 个账号。", messages.WARNING)

    @admin.action(description="导出所选用户 CSV（不含邮箱/密码/联系方式）")
    def export_users_csv(self, request, queryset):
        return _export_users_csv(
            request,
            queryset.exclude(is_bot=True),
            columns=USER_EXPORT_COLUMNS,
            filename="users.csv",
            model_name="User",
        )


@admin.register(BotAccount)
class BotAccountAdmin(UserAdmin):
    """Bot 账号运营页（docs/待确认-Bot演示账号 §4.7），与用户页保持同一套字段与搜索。

    * 只读 Bot 子集：``get_queryset`` 强制 ``is_bot=True``，真人不出现在列表/筛选/导出/动作里；
    * 单行开关：``list_editable=("bot_enabled",)``，勾选后点保存即写库；
    * 一键开关：``toggle-all/`` 自定义 POST 端点（CSRF + ``admin_view`` + change 权限）；
    * 禁用新增与物理删除：Bot 只能由 ``manage.py seed_bots`` 维护，后台只做启停。
    """

    change_list_template = "admin/accounts/botaccount/change_list.html"
    list_display = (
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
    list_filter = ("bot_enabled", "college_code", "major_code", "gender")
    search_fields = UserAdmin.search_fields
    list_editable = ("bot_enabled",)
    ordering = ("uid",)
    readonly_fields = ("uid", "is_bot", "last_login", "created_at", "updated_at")
    actions = ("enable_bots", "disable_bots", "export_users_csv")
    fieldsets = (
        (None, {"fields": ("uid", "email", "password")}),
        (
            "个人信息",
            {
                "fields": (
                    "nickname",
                    "gender",
                    "grade",
                    "college",
                    "college_code",
                    "major",
                    "major_code",
                )
            },
        ),
        (
            "角色与状态",
            {"fields": ("role", "status", "is_staff", "is_active", "is_bot", "bot_enabled")},
        ),
        ("权限", {"fields": ("groups", "user_permissions")}),
        ("时间", {"fields": ("last_login", "created_at", "updated_at")}),
    )

    #: 必须先让父类 ``get_queryset`` 放行 Bot（``include_bots=True``）再收窄成 Bot 子集；
    #: 顺序反了（父类仍 exclude(is_bot=True)）会让本页永远 0 行，这是本页最容易踩的坑。
    include_bots = True

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_bot=True)

    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def get_urls(self):
        custom_urls = [
            path(
                "toggle-all/",
                self.admin_site.admin_view(require_POST(self.toggle_all_bots)),
                name="accounts_botaccount_toggle_all",
            ),
        ]
        return custom_urls + super().get_urls()

    def toggle_all_bots(self, request):
        """一键启用/停用全部 Bot（POST，参数 ``enabled=true|false``），并写审计留痕。"""
        if not self.has_change_permission(request):
            raise PermissionDenied("没有修改 Bot 账号的权限")
        raw = str(request.POST.get("enabled") or "").strip().lower()
        if raw not in {"true", "false"}:
            return HttpResponseBadRequest("enabled 参数必须是 true 或 false")
        enabled = raw == "true"
        with transaction.atomic():
            updated = BotAccount.objects.filter(is_bot=True).update(
                bot_enabled=enabled, updated_at=timezone.now()
            )
            write_audit(
                "BOT_TOGGLE_ALL",
                "user",
                None,
                actor=request.user,
                meta={"model": "BotAccount", "scope": "all", "enabled": enabled, "count": updated},
                request_id=_request_id(request),
            )
        action_label = "启用" if enabled else "停用"
        self.message_user(request, f"已{action_label}全部 {updated} 个 Bot 账号。", messages.SUCCESS)
        return redirect(reverse(f"{self.admin_site.name}:accounts_botaccount_changelist"))

    @admin.action(description="启用所选 Bot")
    def enable_bots(self, request, queryset):
        self._set_bots_enabled(request, queryset, True, audit_action="BOT_BULK_ENABLED", label="启用")

    @admin.action(description="停用所选 Bot")
    def disable_bots(self, request, queryset):
        self._set_bots_enabled(request, queryset, False, audit_action="BOT_BULK_DISABLED", label="停用")

    def _set_bots_enabled(self, request, queryset, enabled: bool, *, audit_action: str, label: str) -> None:
        # 双保险：动作 queryset 再按 is_bot=True 过滤一次，任何情况下都不会改到真人。
        bots = queryset.filter(is_bot=True)
        with transaction.atomic():
            updated = bots.update(bot_enabled=enabled, updated_at=timezone.now())
            write_audit(
                audit_action,
                "user",
                None,
                actor=request.user,
                meta={
                    "model": "BotAccount",
                    "scope": "selected",
                    "enabled": enabled,
                    "count": updated,
                },
                request_id=_request_id(request),
            )
        if updated:
            self.message_user(request, f"已{label} {updated} 个 Bot 账号。", messages.SUCCESS)
        else:
            self.message_user(request, "所选账号中没有 Bot。", messages.WARNING)

    def save_model(self, request, obj, form, change: bool) -> None:
        """单行/详情页改动 ``bot_enabled`` 时补一条审计（list_editable 走 ``save_form``→本方法）。"""
        super().save_model(request, obj, form, change)
        if "bot_enabled" in getattr(form, "changed_data", ()):
            write_audit(
                "BOT_TOGGLED",
                "user",
                obj.pk,
                actor=request.user,
                meta={"model": "BotAccount", "enabled": obj.bot_enabled, "via": "inline"},
                request_id=_request_id(request),
            )

    @admin.action(description="导出所选 Bot CSV（白名单列 + is_bot/bot_enabled）")
    def export_users_csv(self, request, queryset):
        return _export_users_csv(
            request,
            queryset.filter(is_bot=True),
            columns=BOT_EXPORT_COLUMNS,
            filename="bots.csv",
            model_name="BotAccount",
        )

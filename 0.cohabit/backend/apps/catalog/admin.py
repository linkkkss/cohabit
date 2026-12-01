from django.contrib import admin

from apps.catalog.models import College, Major


class NoDeleteAdmin(admin.ModelAdmin):
    """目录数据不做物理删除：停用请改 is_active，避免破坏历史快照引用。

    code 是 User/Room 快照与 ``import_catalog`` 的对齐键：新增时可填，编辑时只读，
    避免后台改码后名称快照、专业归属与导入结果对不上。
    """

    readonly_fields = ("created_at", "updated_at")

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None and "code" not in fields:
            fields.insert(0, "code")
        return tuple(fields)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(College)
class CollegeAdmin(NoDeleteAdmin):
    list_display = ("code", "name", "sort_order", "is_active", "updated_at")
    list_editable = ("sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")
    ordering = ("sort_order", "code")


@admin.register(Major)
class MajorAdmin(NoDeleteAdmin):
    list_display = ("code", "name", "college", "sort_order", "is_active", "updated_at")
    list_editable = ("sort_order", "is_active")
    list_filter = ("is_active", "college")
    search_fields = ("code", "name", "college__name")
    autocomplete_fields = ("college",)
    list_select_related = ("college",)
    ordering = ("sort_order", "code")

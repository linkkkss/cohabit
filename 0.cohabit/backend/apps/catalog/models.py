from django.db import models

from apps.core.models import BaseModel


class College(BaseModel):
    """学院目录项。code 为院系代码，导入时用于和旧数据/外部表对齐。"""

    code = models.CharField("学院代码", max_length=8, unique=True)
    name = models.CharField("学院名称", max_length=64, unique=True)
    sort_order = models.PositiveIntegerField("排序", default=0)
    is_active = models.BooleanField("是否启用", default=True)

    class Meta:
        db_table = "catalog_college"
        ordering = ("sort_order", "code")
        verbose_name = "学院"
        verbose_name_plural = "学院"

    def __str__(self) -> str:
        return f"{self.code}-{self.name}"

    @property
    def label(self) -> str:
        return f"{self.code}-{self.name}"


class Major(BaseModel):
    """专业目录项。code 全局唯一（同码不同学院视为同一专业）。"""

    code = models.CharField("专业代码", max_length=8, unique=True)
    name = models.CharField("专业名称", max_length=64)
    college = models.ForeignKey(
        College,
        verbose_name="所属学院",
        on_delete=models.PROTECT,
        related_name="majors",
    )
    sort_order = models.PositiveIntegerField("排序", default=0)
    is_active = models.BooleanField("是否启用", default=True)

    class Meta:
        db_table = "catalog_major"
        ordering = ("sort_order", "code")
        constraints = [
            models.UniqueConstraint(
                fields=("college", "name"),
                name="uniq_major_college_name",
            )
        ]
        verbose_name = "专业"
        verbose_name_plural = "专业"

    def __str__(self) -> str:
        return f"{self.code}-{self.name}"

    @property
    def label(self) -> str:
        return f"{self.code}-{self.name}"

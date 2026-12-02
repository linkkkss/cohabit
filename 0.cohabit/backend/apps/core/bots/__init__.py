"""Bot 数据池与确定性生成器（纯函数，供 ``seed_bots`` 与管理后台复用）。

本包不访问数据库、不依赖 Django 运行时；同一输入永远得到同一输出。
入口见 ``apps.core.bots.generator``。
"""

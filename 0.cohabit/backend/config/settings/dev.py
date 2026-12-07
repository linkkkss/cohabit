"""Local development settings."""
import socket

from .base import *  # noqa: F401,F403
from .base import env_list


def _lan_vite_origins() -> tuple[str, ...]:
    """本机内网地址上的 Vite 端口，也算可信 Origin。

    Vite 用 ``--host 0.0.0.0`` 起服务后，同学是用 ``http://<内网IP>:5173`` 打开的，
    浏览器发出的 Origin 就是这个地址。不把它加进白名单的话，``POST /api/auth/refresh``
    会被 CSRF 拦成 403，表现就是「登录成功了但立刻又被踢回登录页」。
    内网 IP 会随 DHCP 变，所以这里运行时现取，而不是写死。
    """
    ips: set[str] = set()
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("10.255.255.255", 1))  # 只取出口网卡地址，不发包
            ips.add(probe.getsockname()[0])
        finally:
            probe.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass

    origins: list[str] = []
    for ip in sorted(ips):
        if ip.startswith("127."):
            continue
        if ip.startswith(("10.", "192.168.", "172.")):
            origins.append(f"http://{ip}:5173")
            origins.append(f"http://{ip}:5174")
    return tuple(origins)


DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

# Vite dev/preview 代理 /admin 到后端时，浏览器 Origin 是前端地址而 Django 看到的
# Host 是代理目标地址，需要显式信任本地 Vite 端口（5173/5174/4173）。
# 仍可用环境变量 ``CSRF_TRUSTED_ORIGINS``（逗号分隔）整体覆盖。
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    ",".join(
        (
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:5174",
            "http://localhost:5174",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        )
        + _lan_vite_origins()
    ),
)

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

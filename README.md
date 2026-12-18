# Cohabit · 寝投意合

> 先聊清楚，再住一起。

**Cohabit** 是面向高校学生的组寝匹配与寝室协作平台。学生通过人物画像表达作息、生活习惯与边界，系统以同院系、同性别为前提给出匹配度与红线提醒，再通过双向确认建立寝室，把“找室友”从碰运气变成有依据、可撤回的选择。

[在线体验](https://cohabit.poteto.best/) · [用户使用手册](docs/用户使用手册.md) · [管理员使用手册](docs/管理员使用手册.md)

![Version](https://img.shields.io/badge/version-v1.0.0-6C5CE7)
![Vue](https://img.shields.io/badge/Vue-3-42b883?logo=vuedotjs&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)

---

<a id="intro"></a>

## 项目简介

组寝不是简单地把名字凑在一起。作息不同、卫生习惯不同、对声音和边界的要求不同，都会在真正住到一起后放大。Cohabit 把这些问题前置到匹配阶段：

- **先了解，再决定**：用结构化问卷形成可比较的人物画像，再把权重、标签重合和红线冲突拆开解释。
- **有边界地联系**：只有一方明确接受后才会互见联系方式，任何一方都可以结束了解；举报、拉黑、注销都有明确的后台流转与数据边界。
- **可解释的匹配**：同院系、同性别是硬前提；六维相似度、共同标签和红线冲突分别展示，不把“分数高”等同于“一定合适”。
- **完整的组寝闭环**：支持邀请、向寝室申请、异步“我先同意”、二次确认、成寝后管理，以及房主转让、成员退出、强制解散等状态流转。

数据只用于同学院、同性别的舍友匹配；联系方式默认不可见，需双方在组寝流程中同意后展示。

<a id="online"></a>

## 在线体验

固定网址：**<https://cohabit.poteto.best/>**

当前为公开演示环境，内置演示账号与演示数据，数据可能被重置。**请勿填写真实手机号、微信号、QQ 或其他敏感信息。**

| 身份 | 账号 | 密码 | 入口 |
|---|---|---|---|
| 学生（男） | `demo_hg_01@stu.edu.cn` | `Demo1234!` | <https://cohabit.poteto.best/login> |
| 学生（女） | `demo_hg_02@stu.edu.cn` | `Demo1234!` | <https://cohabit.poteto.best/login> |
| 管理员 | 不公开（由站点管理员提供） | — | <https://cohabit.poteto.best/admin/> |

演示环境开启了公开演示注册：发送验证码接口会返回固定验证码 `123456`，不发送真实邮件；本地邀请码默认非必填。若需要真实邮箱注册，应关闭 `PUBLIC_DEMO_REGISTER` 并配置邮件发送。

<a id="features"></a>

## 核心功能

| 模块 | 能做什么 |
|---|---|
| 注册与登录 | 校园邮箱验证码注册、登录、刷新会话、查看与修改个人资料、注销账号 |
| 人物画像 | 四步问卷：基础资料、硬性要求、软性偏好、标签与自述；完成后显示完整度与六维画像 |
| 智能匹配 | 按学院、性别、专业、最低匹配度筛选；展示匹配理由、维度得分和红线冲突；100% 匹配可优先展示 |
| 组寝请求 | 邀请室友、向招募中的寝室申请；接受后进入联系方式阶段，支持“我先同意”、二次确认、拒绝、撤回、结束了解 |
| 寝室 | 我的寝室、寝室广场、成员与转让、容量与标签、房主管理、成员退出；公开分享页只展示必要信息 |
| 通知中心 | 组寝、转让、系统与时间窗提醒；未读/全部筛选、单条已读与全部已读 |
| 安全与隐私 | 举报、拉黑/解除拉黑、联系方式可见性控制、账号注销、规则与隐私说明 |
| 时间窗 | 按学院开放组寝窗口；关闭期间可浏览、编辑资料、处理已有事务，但限制新的组寝写操作 |
| 运营后台 | 学院专业目录、用户与 Bot 管理、寝室/成员/转让、组寝请求、通知、举报、拉黑、时间窗、审计日志、健康检查与 CSV 导出 |

### 组寝主流程

```text
注册 → 完成画像问卷 → 匹配候选人
   ├─ 发送邀请 → 对方接受 → 互见联系方式 → 双方二次确认 → 组成寝室
   └─ 向寝室申请 → 房主接受 → 互见联系方式 → 双方二次确认 → 加入寝室
```

- 不能一键直接加入寝室：无论是邀请还是申请，都要经过对方同意与控制节奏。
- 联系方式只在接受后、且双方勾选愿意公开的范围内显示；请求结束或过期后立即隐藏。
- 成寝时，双方其他进行中的请求会自动关闭，避免一人同时进入多个寝室。
- 房主可以在“我的寝室”中对成员发起转让；转让 24 小时内未处理自动过期。

<a id="stack"></a>

## 技术架构

| 层 | 技术 |
|---|---|
| 前端 | Vue 3、TypeScript、Vite 7、Pinia、Vue Router、Tailwind CSS 4、ECharts |
| 后端 | Django 5.2、Django REST Framework、SimpleJWT、Django Admin |
| 数据库 | PostgreSQL 16 |
| 测试 | Pytest / Django Test、Ruff、Vitest、Vue-TSC |
| 部署 | Docker 多阶段构建、Gunicorn、Poteto 托管平台 |

```text
浏览器
  │ HTTPS
  ▼
Poteto 托管域名（固定 URL + HTTPS）
  └─ 单个 Docker 容器
       ├─ Django + Gunicorn
       │    ├─ /api/       REST API（JSON、JWT）
       │    ├─ /admin/     Django Admin
       │    ├─ /static/、/media/  静态资源与上传文件
       │    └─ /           已构建的 Vue SPA（history fallback）
       └─ PostgreSQL 16（托管数据库）
```

前端构建产物在 Docker 构建阶段生成，并与后端一起打包；生产环境只暴露一个域名。API、Admin 和 SPA 使用同一站点，因此生产构建不写入本地 API 地址或预览开关。

<a id="start"></a>

## 本地启动

### 前置条件

- Python 3.12
- Node.js 22 或 24（需要 `npm`）
- PostgreSQL 16（本地开发默认端口 `5433`，数据目录 `0.cohabit/.pgdata`）

### Windows 一键脚本

工程根目录为 `0.cohabit/`。在 PowerShell 中执行：

```powershell
cd D:\cohabit\0.cohabit
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 up
```

`dev.ps1` 会检查运行环境、按需创建虚拟环境和安装依赖、准备 `.env` / `frontend/.env.local`、启动本地 PostgreSQL（默认 `5433`）、Django（`8000`）和 Vite（`5173`），并在数据库为空时写入演示数据。脚本不会自动安装 Python、Node 或 PostgreSQL。

常用命令：

```powershell
.\scripts\dev.ps1 status   # 查看服务状态
.\scripts\dev.ps1 start    # 启动服务（不重置数据）
.\scripts\dev.ps1 stop     # 停止前后端；加 -Postgres 同时停本地 PostgreSQL
.\scripts\dev.ps1 reset -Force   # 清空本地数据库并重新写入演示数据（会丢数据）
.\scripts\dev.ps1 help
```

本地地址：

- 学生端：<http://127.0.0.1:5173/>
- 管理后台：<http://127.0.0.1:8000/admin/>
- 健康检查：<http://127.0.0.1:8000/api/health/>

> `reset -Force` 仅用于本地演示环境，会清空当前本地数据库中的数据，不要在正式库或需要保留数据的环境执行。

### 手动启动

如果不使用脚本：

```powershell
cd D:\cohabit\0.cohabit\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements\dev.txt
# 复制 .env.example 为 .env，按实际数据库修改 DATABASE_URL
python manage.py migrate
python manage.py seed_demo --reset
python manage.py runserver 127.0.0.1:8000
```

另开终端启动前端：

```powershell
cd D:\cohabit\0.cohabit\frontend
npm ci
npm run dev
```

本地 `/api/health/` 应返回 `status: ok`；后端启动后可通过 `/api/docs/` 查看 API 文档（若启用），通过 `/api/schema/` 获取 OpenAPI schema。

<a id="deploy"></a>

## 生产部署

仓库内已准备：

- `0.cohabit/Dockerfile`：Node 前端构建 + Python 3.12 + Gunicorn 单镜像；
- `0.cohabit/poteto.json`：容器运行时、端口 `8000`、健康检查 `/api/health`；
- `0.cohabit/backend/config/settings/prod.py`：生产安全设置（HTTPS 重定向、Secure Cookie、HSTS、代理头等）。

Poteto 部署命令示例（需要先完成平台登录）：

```powershell
poteto login --production --manage-project
cd D:\cohabit\0.cohabit
poteto deploy . --prod --remote-build --project <PROJECT_ID>
```

首次部署会执行 `python manage.py migrate --noinput && python manage.py load_initial_data`。`load_initial_data` 只负责空库初始化；已有数据的环境应使用数据库备份/恢复，不应反复执行种子重置。

生产关键环境变量：

| 变量 | 说明 |
|---|---|
| `DJANGO_SETTINGS_MODULE` | 固定为 `config.settings.prod`（Dockerfile 已设置） |
| `SECRET_KEY` | 必须替换为高强度随机值 |
| `DEBUG` | 必须为 `false` |
| `ALLOWED_HOSTS` | 线上域名，例如 `cohabit.poteto.best` |
| `CSRF_TRUSTED_ORIGINS` | `https://<线上域名>` |
| `DATABASE_URL` | 托管 PostgreSQL 连接串 |
| `PUBLIC_DEMO_REGISTER` | `true` 时使用固定演示验证码；正式对外建议 `false` 并配置邮件 |
| `INVITE_REQUIRED` | `true` 时注册必须填写有效邀请码 |
| `TIME_ZONE` | 建议 `Asia/Shanghai` |
| `WEB_CONCURRENCY` | Gunicorn worker 数，默认 1 |
| `GUNICORN_THREADS` | 每 worker 线程数，默认 2 |
| `API_PAGE_SIZE` | 分页大小，默认 20 |

正式环境不建议使用演示账号、演示密码或 `seed_demo`。管理员在后台首次登录后应立即修改初始密码，并核实 `is_staff` / `is_superuser` 名单。

<a id="tests"></a>

## 测试与质量

在 `0.cohabit/backend`：

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check apps config
```

在 `0.cohabit/frontend`：

```powershell
npm run typecheck
npm run test
npm run build
```

当前版本参考基线：后端 958 个测试通过、2 个跳过；前端 51 个测试通过；前端生产构建通过（约 370 个模块）。具体数字以本地/CI 最新执行结果为准。

<a id="structure"></a>

## 项目结构

```text
cohabit/
├─ 0.cohabit/                  # 应用工程根目录
│  ├─ backend/                 # Django 后端
│  │  ├─ apps/                 # 业务模块：accounts, profiles, catalog, matching,
│  │  │                        # connections, rooms, notifications, adminops, core
│  │  ├─ config/               # settings / urls / wsgi / asgi
│  │  ├─ manage.py
│  │  └─ requirements/
│  ├─ frontend/                # Vue 3 前端
│  │  └─ src/{api,components,layouts,router,stores,styles,views}
│  ├─ scripts/dev.ps1          # Windows 本地开发脚本
│  ├─ Dockerfile
│  └─ poteto.json
├─ docs/                       # 用户、管理员、接口、数据与设计文档
├─ README.md
└─ runtime-architecture.png
```

说明：源码、配置和部署文件统一放在 `0.cohabit/`；`docs/` 存放面向使用者、管理员和开发者的文档。

<a id="docs"></a>

## 文档

| 文档 | 用途 |
|---|---|
| [用户使用手册](docs/用户使用手册.md) | 学生端完整操作说明、常见问题 |
| [管理员使用手册](docs/管理员使用手册.md) | 后台权限、审核、导出、运维与安全合规 |
| [API 契约](docs/04-API契约.md) / [OpenAPI](docs/openapi.yaml) | 接口清单、请求响应与错误码 |
| [组寝状态机](docs/02-组寝状态机.md) / [数据字典与问卷](docs/03-数据字典与问卷.md) | 状态流转与数据结构 |
| [ER 图](docs/ER-v2.md) | 实体关系与字段说明 |
| [种子数据说明](docs/seed-spec.md) | 演示数据与初始化口径 |
| [开发手册](<docs/开发手册(v2).md>) / [模块地图](docs/模块地图.md) | 开发约定与代码模块说明 |

<a id="feedback"></a>

## 反馈与贡献

- 使用中遇到问题，请保留页面提示、操作时间和必要截图；涉及个人隐私的内容请先打码。
- 发现安全或隐私问题时，请通过项目维护渠道反馈，不要在公开 issue 中粘贴联系方式、验证码或数据库连接串。
- 代码改动请尽量保持单一主题，提交前完成后端测试、前端测试与构建，并更新相关文档。

<a id="license"></a>

## 许可

本项目未声明开源许可证。如需使用、修改或分发，请先联系项目维护者确认授权方式。

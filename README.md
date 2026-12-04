# FlowDesk：企业级 FastAPI + React 工单系统

> 一个可以真正“读进去”的 FastAPI 企业项目参考实现。重点不是把 CRUD 写得更长，而是展示企业项目里那些**决定系统能否长期维护**的东西：分层边界、事务、权限、状态机、并发、审计、可观测性、迁移、测试和交付。

项目主题是企业内部工单系统：员工提交 IT/行政工单，客服处理，管理员管理账号并查看审计日志。后端 FastAPI 提供 API，前端 React 负责完整操作界面。

- Python 3.11 / FastAPI / Pydantic v2
- SQLAlchemy 2.0 Async + Alembic，SQLite 本地开箱即用，PostgreSQL 生产可用
- JWT 访问令牌 + 刷新令牌，Argon2 密码哈希
- 分层架构、RBAC + 对象级权限、工单状态机、乐观锁
- 统一错误协议、请求 ID、结构化日志、健康探针、审计日志
- React 19 + TypeScript + Vite 前端，Token 自动刷新、响应式布局
- Pytest / Ruff / Mypy / 前端构建 / GitHub Actions / Docker Compose

![FlowDesk 工单详情](docs/images/ticket-detail.png)

---

## 1. 先看它解决了什么问题

很多 FastAPI 教程项目只有 `main.py + models.py + routes.py`。能跑，但一旦需求变成下面这样，代码会迅速失控：

- 普通员工只能看到自己提交的工单，客服能看到全部；
- 提单人只能修改 `open` 状态的工单，客服才能流转状态；
- 两个客服同时处理同一张工单，不能互相覆盖；
- 内部备注不能让提单人看到；
- 管理员改了某人角色，旧 JWT 不能继续保留高权限；
- 所有关键写操作要能追溯“谁在哪个请求里改了什么”；
- 生产环境禁止使用开发默认密钥；
- 数据库结构变更必须可审计、可回滚。

FlowDesk 把这些规则放进了明确的位置，而不是散落在路由函数里。

### 你将在这个项目里看到

| 企业开发关注点 | 项目中的落点 |
|---|---|
| 配置与代码分离 | `app/core/config.py`，启动时校验，生产环境拒绝默认密钥 |
| 分层与依赖方向 | `api -> services -> repositories -> models` |
| 事务边界 | Service 内显式 `commit`，业务变更与审计同事务 |
| 认证 | `app/core/security.py`、`app/api/deps.py` |
| 授权 | 路由级角色守卫 + Service 内对象级权限 |
| 领域规则 | `ALLOWED_TRANSITIONS` 状态机、字段级修改权限 |
| 并发控制 | 客户端版本号 + SQLAlchemy `version_id_col` |
| 审计 | `audit_logs`，包含 actor、action、entity、request_id |
| 错误契约 | `app/api/errors.py`，稳定错误码，敏感输入不回显 |
| 可观测性 | `X-Request-ID`、JSON 日志、liveness/readiness |
| 数据库演进 | `migrations/`，升级/降级均验证 |
| 前端对接 | `frontend/`，Token 自动刷新、RBAC 导航、409 冲突处理 |
| 质量门禁 | Ruff、Mypy strict、30 个 Pytest 用例、前端 `tsc + vite build`、CI |
| 交付 | 非 root Docker 镜像、Compose、健康检查 |

---

## 2. 架构一览

```mermaid
flowchart LR
    C[Client] --> M[Middleware<br/>Request ID / CORS / 日志 / 安全头]
    M --> R[API Router<br/>参数校验 / 响应模型]
    R --> D[Dependencies<br/>认证 / 角色守卫 / Service 工厂]
    D --> S[Service<br/>权限 / 状态机 / 事务 / 审计]
    S --> P[Repository<br/>查询与持久化]
    P --> DB[(SQLite / PostgreSQL)]
    S --> A[(Audit Log)]
```

### 依赖规则

```text
api  ───────▶ services ───────▶ repositories ───────▶ models / db
 │                │
 └──▶ schemas ◀───┘
```

- **API 层**只处理 HTTP：解析参数、调用 Service、声明响应模型。
- **Service 层**承载业务规则：谁能改、能改成什么状态、何时提交事务。
- **Repository 层**只做数据访问，不判断权限，不依赖 FastAPI。
- **Model 层**只描述持久化结构；对外契约由 `schemas/` 单独定义。
- 业务异常不继承 `HTTPException`，Service 可被定时任务、CLI 复用。

### 一次写请求的生命周期

1. `RequestContextMiddleware` 生成/校验 `X-Request-ID`，写入 `contextvars`。
2. `AccessLogMiddleware` 记录方法、路径、状态码、耗时。
3. FastAPI 校验请求体，注入数据库 Session、当前用户、Service。
4. `get_current_user` 解码 JWT，并**重新查询数据库**确认用户仍存在、仍启用。
5. Service 加载目标资源，执行对象级权限判断和领域规则。
6. Service 写业务表，同时写审计表，然后**显式 commit**。
7. 统一异常处理器把业务异常映射成稳定的错误 JSON。
8. 响应写入 `X-Request-ID`，访问日志带同一个 ID。

更详细的设计取舍见 [docs/2-架构设计.md](docs/2-架构设计.md)。

---

## 3. 目录结构

```text
.
├── app/
│   ├── main.py                  # 应用装配：路由、中间件、异常处理、lifespan
│   ├── api/
│   │   ├── deps.py              # 认证依赖、角色守卫、Service 工厂
│   │   ├── errors.py            # 统一异常 -> HTTP 响应
│   │   ├── health.py            # /health/live、/health/ready
│   │   └── v1/
│   │       ├── router.py        # v1 路由聚合
│   │       └── endpoints/       # auth / users / tickets / audit
│   ├── core/
│   │   ├── config.py            # Pydantic Settings，生产安全校验
│   │   ├── security.py          # Argon2 + JWT
│   │   ├── exceptions.py        # 业务异常体系
│   │   ├── pagination.py        # 统一分页协议
│   │   ├── context.py           # request_id / user_id 上下文
│   │   └── logging.py           # JSON / 文本日志
│   ├── db/                      # Base、engine、Session、SQLite 外键 PRAGMA
│   ├── middleware/              # 请求上下文、访问日志、安全响应头
│   ├── models/                  # SQLAlchemy 模型、领域枚举、状态机
│   ├── repositories/            # 数据访问
│   ├── schemas/                 # Pydantic 输入/输出契约
│   └── services/                # 业务编排与事务边界
├── main.py                      # PyCharm / 命令行启动入口
├── migrations/                  # Alembic 环境与版本脚本
├── scripts/seed.py              # 幂等创建初始管理员
├── tests/                       # API 级集成测试 + 测试数据库隔离
├── frontend/                    # React + TypeScript + Vite 前端
│   ├── src/
│   │   ├── lib/api.ts           # fetch、Token 自动刷新、统一错误
│   │   ├── lib/endpoints.ts     # 类型化 API 调用
│   │   ├── context/             # 登录会话、Toast
│   │   ├── components/          # 布局、表格、弹窗、徽章
│   │   └── views/               # 登录 / 工单 / 详情 / 用户 / 审计
│   ├── README.md                # 前端说明与练习
│   └── package.json
├── docs/
│   ├── 1-PyCharm调试指南.md     # 断点、条件断点与调试排查
│   ├── 2-架构设计.md            # 架构与关键决策
│   ├── 3-学习指南.md            # 阅读顺序、练习与代码评审清单
│   ├── 4-工单统计接口.md        # 单接口功能契约与后端实现指南
│   ├── 项目结构总结.md          # 项目结构与高阶用法
│   ├── 接口示例.http            # 可直接执行的 HTTP 请求示例
│   └── images/                  # 界面截图
├── .github/workflows/ci.yml     # 后端质量 / PostgreSQL 迁移 / 前端构建
├── Dockerfile                   # 非 root、健康检查
├── compose.yaml                 # API + PostgreSQL
├── alembic.ini
├── pyproject.toml               # 依赖、Ruff、Mypy、Pytest 配置
├── Makefile
└── LICENSE
```

---

## 4. 快速开始（Windows PowerShell）

在项目根目录执行：

```powershell
cd "D:\path\to\FlowDesk"

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

Copy-Item .env.example .env
python -m alembic upgrade head
python -m scripts.seed

python -m uvicorn app.main:app --reload
```

如果 PowerShell 禁止执行激活脚本，可以不激活，直接使用虚拟环境解释器：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

启动后：

- Web 前端：<http://127.0.0.1:5173>（需另开终端启动，见下）
- Swagger：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/health/ready>
- OpenAPI：<http://127.0.0.1:8000/openapi.json>

另开一个终端启动前端：

```powershell
cd "D:\path\to\FlowDesk\frontend"
npm install
npm run dev
```

如果后端端口不是 8000，在 `frontend/.env` 中设置 `VITE_API_BASE_URL`，并同步后端 `CORS_ORIGINS`。默认已允许 `http://localhost:5173` 和 `http://127.0.0.1:5173`。

默认初始化管理员（来自 `.env.example`，**只用于本地**）：

```text
邮箱：admin@flowdesk.io
密码：Admin12345!
```

修改 `.env` 中的 `BOOTSTRAP_ADMIN_*`，或给 seed 脚本传参：

```powershell
python -m scripts.seed --email admin@your-company.com --password "S3cure-Passw0rd" --name "平台管理员"
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload

# 另一个终端
cd frontend
npm install
npm run dev
```

### 在 PyCharm 中运行

项目根目录提供了 `main.py`，它是专门给 IDE / 命令行用的启动入口：

```powershell
python main.py              # 启动在 127.0.0.1:8000，不自动重载
python main.py --reload     # 开发时自动重载
python main.py --port 8001  # 端口被占用时换端口
```

PyCharm 配置步骤：

1. 用 PyCharm 打开项目根目录（能看到 `main.py`、`app/`、`frontend/` 的那一层），不要只打开 `app/`。
2. `File -> Settings -> Project -> Python Interpreter`，选择现有虚拟环境：
   `项目根目录\.venv\Scripts\python.exe`。
3. 在项目树中右键根目录的 `main.py`，选择 **Run 'main'**。
4. 如果要调试，点击 **Debug 'main'**，在 `app/` 里打断点即可。
5. 如果工作目录不对，打开 `Run -> Edit Configurations`，把 **Working directory** 设为项目根目录（`$ProjectFileDir$`）。

注意：

- **不要直接运行 `app/main.py`**。它负责装配 FastAPI 应用，直接执行不会启动服务器，还可能出现 `ModuleNotFoundError: app`。
- 调试时不要加 `--reload`。自动重载会启动子进程，PyCharm 断点可能失效；需要热重载时再用 `python main.py --reload`。
- 如果坚持用 Uvicorn 配置，选择 **Module name** 为 `uvicorn`，Parameters 填 `app.main:app --reload`，Working directory 设为项目根目录。

断点设置、条件断点、异常捕获、断点不生效的排查步骤见 [docs/1-PyCharm调试指南.md](docs/1-PyCharm调试指南.md)。

---

## 5. 第一次体验：5 分钟走完主流程

### 方式 A：Web 前端（推荐）

1. 打开 <http://127.0.0.1:5173>，使用演示账号登录。
2. 点击“新建工单”，填写标题、描述和优先级。
3. 进入工单详情，把状态改为“处理中”，点击“指派给我”。
4. 添加一条评论，再打开“内部备注”写一条内部记录。
5. 打开“用户与权限”，注册另一个账号后把它提升为客服。
6. 打开“审计日志”，查看创建、流转、指派、评论的完整记录。
7. 用提单人账号登录，验证内部备注不可见、管理入口消失、只能取消自己的待处理工单。

![工单工作台](docs/images/dashboard.png)

### 方式 B：Swagger UI

1. 打开 `/docs`。
2. `POST /api/v1/auth/register` 注册一个普通用户。
3. 点击右上角 **Authorize**，用该邮箱和密码登录（OAuth2 password flow）。
4. `POST /api/v1/tickets` 创建工单。
5. 用管理员账号重新 Authorize，`PATCH /api/v1/tickets/{id}` 把工单流转到 `in_progress` 并指派给自己。
6. 添加一条公开评论，再添加一条 `is_internal=true` 的内部备注。
7. 换回普通用户读取评论：内部备注不可见。
8. 管理员查看 `/api/v1/audit-logs`：能看到创建、流转、评论的审计记录。

### 方式 C：PowerShell

```powershell
$base = "http://127.0.0.1:8000"

# 登录，拿 access token
$login = Invoke-RestMethod -Method Post -Uri "$base/api/v1/auth/token" `
  -Body @{ username = "admin@flowdesk.io"; password = "Admin12345!" }
$headers = @{ Authorization = "Bearer $($login.access_token)" }

# 创建工单
$ticket = Invoke-RestMethod -Method Post -Uri "$base/api/v1/tickets" -Headers $headers `
  -ContentType "application/json; charset=utf-8" `
  -Body (@{
    title = "VPN 无法连接"
    description = "在家办公时 VPN 客户端一直提示超时，需要协助排查。"
    priority = "high"
  } | ConvertTo-Json)

# 流转 + 指派（version 用于乐观锁）
Invoke-RestMethod -Method Patch -Uri "$base/api/v1/tickets/$($ticket.id)" -Headers $headers `
  -ContentType "application/json; charset=utf-8" `
  -Body (@{ status = "in_progress"; assignee_id = 1; version = 1 } | ConvertTo-Json)

# 查看审计
Invoke-RestMethod -Uri "$base/api/v1/audit-logs?action=ticket.created" -Headers $headers
```

更多请求见 [docs/接口示例.http](docs/接口示例.http)。

---

## 6. 权限模型

### 角色

| 角色 | 说明 |
|---|---|
| `requester` | 普通提单人 |
| `agent` | 客服，处理并指派工单 |
| `admin` | 管理员，管理账号、查看审计、处理工单 |

### 权限矩阵

| 能力 | requester | agent | admin |
|---|---|---|---|
| 创建工单 | ✅ | ✅ | ✅ |
| 查看工单列表 | 仅自己提交/被指派 | 全部 | 全部 |
| 查看他人工单详情 | ❌（返回 404） | ✅ | ✅ |
| 修改标题/描述/优先级 | 仅自己且 `open` | ✅ | ✅ |
| 取消工单 | 仅自己且 `open -> cancelled` | ✅ | ✅ |
| 流转状态 | ❌ | ✅（受状态机约束） | ✅ |
| 指派客服 | ❌ | ✅ | ✅ |
| 查看可指派员工列表 | ❌ | ✅ | ✅ |
| 公开评论 | ✅ | ✅ | ✅ |
| 内部备注 | ❌（伪造会被降级） | ✅ | ✅ |
| 用户管理 | ❌ | ❌ | ✅ |
| 审计日志 | ❌ | ❌ | ✅ |

关键实现：

- 路由级守卫用 `require_roles(...)`；
- 资源级权限在 `TicketService._get_visible()` 和 `update_ticket()` 中判断；
- 无权访问返回 **404** 而不是 403，避免泄露资源是否存在；
- JWT 中的 `role` 只用于追踪，授权始终读取数据库最新角色。

---

## 7. 工单状态机

```text
open ─────────▶ in_progress ─────────▶ resolved ─────────▶ closed
 │                   │                     │
 │                   ├──▶ open             └──▶ in_progress
 │                   │
 └──▶ cancelled ◀────┘
        │
        └──▶ open
```

规则集中在 `app/models/enums.py` 的 `ALLOWED_TRANSITIONS`，Service 统一校验。非法流转返回 `422 invalid_status_transition`，并在 `details.allowed_transitions` 中告知可用目标状态。

---

## 8. 关键设计说明

### 8.1 为什么在 Service 里 commit？

```python
await self.audit.record(...)  # 审计与业务改动同一事务
await self.session.commit()
```

如果等 FastAPI 依赖在 `yield` 之后提交，响应可能已经开始发送，提交失败时就无法再返回 409/500。显式事务边界让“业务写入 + 审计写入”原子化，也方便测试和复用。

### 8.2 乐观锁：两个人同时改怎么办？

- 客户端读取工单时得到 `version`；
- 更新时带上 `version`；
- 版本不一致立即返回 `409 stale_ticket_version`，并给出 `current_version`；
- 即使两个请求“同时”通过检查，SQLAlchemy 的 `version_id_col` 仍会在 UPDATE 时发现冲突，再抛 `StaleDataError`。

### 8.3 为什么角色变更立即生效？

`get_current_user` 每次请求都从数据库加载用户。管理员把人降级后，旧 token 即使未过期，下一次请求也按新角色授权。

### 8.4 错误响应长什么样？

```json
{
  "error": {
    "code": "invalid_status_transition",
    "message": "不允许从 open 变更为 closed",
    "details": {
      "current_status": "open",
      "allowed_transitions": ["cancelled", "in_progress"]
    },
    "request_id": "40fae8513eff4ce59f38ffbb282bd945"
  }
}
```

校验错误只返回 `loc / msg / type`，**不会回显原始 `input`**，避免密码等敏感字段进入响应、日志或工单系统。

### 8.5 可观测性

- 每个响应都有 `X-Request-ID`；客户端可传入合法 ID 进行全链路追踪。
- JSON 日志自动附带 `request_id`、`user_id`、`method`、`path`、`status_code`、`duration_ms`。
- `/health/live` 只证明进程活着；`/health/ready` 会检查数据库，适合 K8s readiness probe。
- 访问日志不记录请求体、`Authorization` 和查询字符串。

---

## 9. 配置

配置全部来自环境变量或 `.env`，由 `app/core/config.py` 在启动时校验。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ENVIRONMENT` | `local` | `local/test/staging/production` |
| `DEBUG` | `false` | 生产环境为 true 会启动失败 |
| `DATABASE_URL` | `sqlite+aiosqlite:///./flowdesk.db` | 支持自动转换 `postgresql://` |
| `SECRET_KEY` | 开发默认值 | 生产必须 ≥32 位且非默认值 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | 访问令牌有效期 |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | 刷新令牌有效期 |
| `CORS_ORIGINS` | `localhost/127.0.0.1:5173` 等 | 逗号分隔，前端来源必须在这里 |
| `TRUSTED_HOSTS` | `*` | 生产应配置具体域名 |
| `LOG_LEVEL` / `LOG_JSON` | `INFO` / `true` | 日志格式与级别 |
| `BOOTSTRAP_ADMIN_*` | 本地演示值 | 仅 seed 脚本使用 |

生产环境启动时会拒绝：开发默认/`change-me` 开头的密钥、`DEBUG=true`、CORS `*`。

---

## 10. 数据库迁移

```powershell
# 应用全部迁移
python -m alembic upgrade head

# 新建迁移（修改模型后）
python -m alembic revision --autogenerate -m "add ticket category"

# 查看当前版本
python -m alembic current

# 回滚一步 / 回到空库
python -m alembic downgrade -1
python -m alembic downgrade base
```

企业约定：

1. **迁移文件必须进代码评审**，自动生成后要人工检查（索引、约束、数据回填）。
2. 生产发布用独立的 migrate Job，不要让每个 API 副本在启动时同时迁移。
3. 大表变更采用 expand/contract：先加列、双写、回填，再切读，最后删旧列。
4. 回滚脚本要真实可执行；CI 会在 PostgreSQL 上跑 `upgrade -> seed -> downgrade`。

---

## 11. 测试与质量

```powershell
python -m pytest -q          # 30 passed
python -m ruff check .
python -m ruff format --check .
python -m mypy app

cd frontend
npm run build                # tsc --noEmit + vite build
```

当前测试覆盖：

- 注册、登录、刷新令牌、改密、停用账号；
- 重复邮箱、弱密码、未知字段、敏感输入不回显；
- 管理员用户列表、筛选、角色变更即时生效、自我保护；
- 可指派员工列表（客服/管理员可用）；
- 工单可见性、状态机、字段级权限、指派校验；
- 内部备注隔离、普通用户伪造 `is_internal` 被降级；
- 乐观锁 409、分页/搜索、关闭后只读；
- 审计记录与 request_id；
- 健康探针、错误契约、安全响应头。

测试使用独立 SQLite 文件 + 依赖覆盖，不碰开发数据库。前端通过 `tsc` 严格类型检查与生产构建验证。

---

## 12. Docker Compose

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose exec api python -m scripts.seed
docker compose logs -f api
```

- PostgreSQL 16 + API 两个服务；
- API 以非 root 用户运行，带健康检查；
- 单副本 demo 在启动命令中执行迁移；多副本生产环境请拆分迁移 Job；
- 前端目前以 Vite 独立运行/构建，`dist/` 可交给 Nginx 或 CDN；未放入 Compose，避免把静态资源构建和 API 镜像耦合。

> 当前开发环境未安装 Docker，因此 Compose 未在本机实际启动验证；Dockerfile/Compose 按标准生产镜像思路编写，建议首次使用时先本地 `docker compose build`。

---

## 13. 生产上线前还必须做什么

这个项目是**教学用的生产意识样板**，不是可以直接承载真实业务的成品。上线前至少补齐：

- HTTPS/TLS、WAF、反向代理与真实客户端 IP 信任链；
- 密钥管理（Vault/KMS），禁止长期静态 JWT 密钥；
- Refresh token 轮换、撤销列表/会话表（Redis 或数据库），支持单设备下线；
- 改密/停用/删除账号后立即撤销全部 access token（当前改密只更新哈希，旧 access token 在过期前仍有效）；
- 登录/注册/评论限流（Redis）、验证码、异常登录检测；
- 邮箱验证、忘记密码、MFA；
- 附件上传（对象存储、病毒扫描、大小/类型限制）；
- 可观测性后端：OpenTelemetry、Prometheus 指标、集中日志、告警；
- 数据备份/恢复演练、PII 保留策略、审计日志归档与防篡改；
- 依赖漏洞扫描（pip-audit）、镜像扫描、SBOM；
- 压测与容量评估，连接池/Pool 参数按数据库规格调整；
- 多副本下的迁移策略、灰度发布与回滚预案。

这些不是“项目没写完”，而是企业系统必须结合基础设施和组织流程才能完成的部分。README 明确边界，比假装已经生产就绪更专业。

---

## 14. 建议的阅读顺序

1. `app/main.py`：应用如何装配。
2. `app/core/config.py`：配置如何 fail fast。
3. `app/api/v1/endpoints/tickets.py`：HTTP 层有多薄。
4. `app/services/tickets.py`：业务规则和事务边界。
5. `app/repositories/tickets.py`：查询如何写。
6. `app/models/ticket.py` + `app/models/enums.py`：持久化与领域规则。
7. `app/core/security.py` + `app/api/deps.py`：认证与授权。
8. `app/api/errors.py`：错误契约。
9. `migrations/` 与 `tests/`：变更如何落地、如何证明没坏。
10. `frontend/src/lib/api.ts` + `endpoints.ts`：前端如何消费 API、刷新 Token。
11. `frontend/README.md`：前端目录、设计取舍与练习。

完整学习路线、代码评审清单和 13 个练习题见 [docs/3-学习指南.md](docs/3-学习指南.md)。

项目结构和高阶用法汇总见 [docs/项目结构总结.md](docs/项目结构总结.md)。

后端代码中以 `# [进阶]` 标记了不常见语法、高阶函数和框架机制的位置，搜索这个标记即可集中阅读。

---

## 15. 如何新增一个功能

以“给工单增加分类”为例，企业项目通常按这个顺序改：

1. **迁移**：新增列/索引，写 upgrade 与 downgrade。
2. **Model**：补字段；如果是枚举，先定义领域值。
3. **Schema**：输入、输出、校验规则；注意不要泄露内部字段。
4. **Repository**：只加查询，不写权限。
5. **Service**：权限、业务规则、审计、事务。
6. **Endpoint**：参数、状态码、响应模型。
7. **Test**：正常路径 + 权限边界 + 非法输入 + 并发/冲突。
8. **前端**：同步 `frontend/src/types.ts`、表单、筛选、展示与空状态。
9. **Docs**：更新 OpenAPI 描述、README 权限矩阵、迁移说明。

---

## 16. 前端工程

前端位于 [`frontend/`](frontend/)，是一个独立的 React + TypeScript + Vite SPA：

- 登录/注册，支持演示账号；
- 工单统计卡片：总数、待处理、处理中、未指派（契约见 [docs/4-工单统计接口.md](docs/4-工单统计接口.md)）；
- 工单列表：搜索、状态/优先级过滤、分页、创建；
- 工单详情：状态流转、指派、评论、内部备注、乐观锁冲突处理；
- 用户与权限：角色调整、启停账号（管理员）；
- 审计日志：筛选、查看 details、复制 request_id；
- Access Token 自动刷新、401 全局登出、统一错误提示；
- 桌面与移动端响应式布局。

![登录页](docs/images/login.png)

```powershell
cd frontend
npm install
npm run dev      # http://127.0.0.1:5173
npm run build    # 产物在 frontend/dist
```

前端默认请求 `http://127.0.0.1:8000`，通过 `frontend/.env` 的 `VITE_API_BASE_URL` 覆盖。跨域来源必须加入后端 `CORS_ORIGINS`。

安全边界需要明确：前端隐藏按钮只是体验优化，**所有授权和状态规则仍由后端执行**。当前 Token 存在 `localStorage`，生产项目应评估 BFF + HttpOnly Cookie 等方案，详见 [frontend/README.md](frontend/README.md)。

---

## License

MIT。用于学习与二次开发。

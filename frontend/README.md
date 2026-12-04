# FlowDesk Web

FlowDesk 的 React 前端。目标不是堆组件，而是完整演示一个企业后台如何对接 FastAPI：

- OAuth2 password flow 登录，access/refresh token 自动刷新；
- 角色感知导航与操作按钮；
- 工单统计卡片：总数、待处理、处理中、未指派；
- 工单列表、筛选、分页、创建；
- 工单详情、状态机流转、指派、评论/内部备注；
- 管理员用户管理与审计日志；
- 统一错误提示、加载态、空状态、响应式布局。

![登录页](../docs/images/login.png)

## 技术栈

| 技术 | 用途 |
|---|---|
| React 19 + TypeScript | UI 与类型安全 |
| Vite 8 | 开发服务器与生产构建 |
| 原生 CSS | 设计系统、响应式、无组件库依赖 |
| Fetch API | 后端 HTTP 调用、JWT 自动刷新 |

没有引入 React Router、Redux、UI 组件库。这个项目的目的是把“前后端契约”看清楚，而不是展示框架生态。

## 启动

先确保 FastAPI 跑在 `http://127.0.0.1:8000`：

```powershell
# 项目根目录
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

再启动前端：

```powershell
cd frontend
npm install
npm run dev
```

打开 <http://127.0.0.1:5173>。

默认管理员：

```text
admin@flowdesk.io
Admin12345!
```

如果后端不是 8000 端口，复制环境变量并修改：

```powershell
Copy-Item .env.example .env
# 编辑 VITE_API_BASE_URL
```

或临时指定：

```powershell
$env:VITE_API_BASE_URL="http://127.0.0.1:8001"
npm run dev
```

后端必须允许前端来源。默认 `.env.example` 已包含：

```text
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173
```

## 页面

| 页面 | 角色 | 能力 |
|---|---|---|
| 登录/注册 | 公开 | 登录、注册普通用户、演示账号填入 |
| 工单工作台 | 全部 | 统计卡片；搜索、状态/优先级筛选、分页、新建 |
| 工单详情 | 全部 | 描述、时间线信息、评论；客服可流转/指派/内部备注；提单人可取消 |
| 用户与权限 | 管理员 | 搜索、角色调整、启停账号 |
| 审计日志 | 管理员 | 按 action/实体筛选、复制 request_id、查看 details |

统计卡片的数据来自 `GET /api/v1/tickets/stats`，接口契约与实现说明见 [4-工单统计接口.md](../docs/4-工单统计接口.md)。接口异常时前端会显示降级提示，不影响工单列表。

提单人只看到自己的工单，且界面不会显示管理员导航；但**真正的权限仍由后端判断**，前端隐藏只是体验优化。

## 目录

```text
frontend/
├── src/
│   ├── main.tsx              # React 入口
│   ├── App.tsx               # 会话恢复、视图切换
│   ├── styles.css            # 设计系统与响应式
│   ├── types.ts              # 与后端 schema 对齐的类型和枚举文案
│   ├── context/
│   │   ├── AuthContext.tsx   # 登录、注册、会话恢复、登出
│   │   └── ToastContext.tsx  # 全局轻提示
│   ├── lib/
│   │   ├── api.ts            # fetch 封装、Token 刷新、统一 ApiError
│   │   ├── endpoints.ts      # 按后端资源组织的类型化 API
│   │   └── format.ts         # 时间、姓名缩写、错误文本
│   ├── components/           # Layout、Modal、Pagination、徽章、图标
│   └── views/                # Login / Tickets / TicketDetail / Users / Audit
├── public/favicon.svg
├── index.html
├── vite.config.ts
└── package.json
```

## 对接后端的几个关键点

### 1. OAuth2 password flow

FastAPI 的 `/auth/token` 接收 `application/x-www-form-urlencoded`，不是 JSON：

```ts
const form = new URLSearchParams({ username: email, password });
fetch(`${API_BASE}/api/v1/auth/token`, { method: "POST", body: form });
```

### 2. Access token 自动刷新

`lib/api.ts` 在收到 401 时：

1. 用 refresh token 调用 `/auth/refresh`；
2. 成功则保存新 token，并重放原请求一次；
3. 失败则清理本地 token，广播 `flowdesk:auth-expired`，UI 回到登录页。

多个并发请求同时 401 时，通过共享 `refreshPromise` 只发起一次刷新。

### 3. 统一错误结构

后端错误固定为：

```json
{
  "error": {
    "code": "stale_ticket_version",
    "message": "工单已被其他人修改，请刷新后重试",
    "details": { "current_version": 2 },
    "request_id": "..."
  }
}
```

前端统一转换为 `ApiError`，视图只需展示 `message`。409 时详情页会自动重新加载，避免用户继续基于旧版本操作。

### 4. 乐观锁

更新工单时总是带当前 `version`。后端返回 409 时，前端提示并刷新，而不是静默覆盖。

### 5. 时间解析

SQLite 返回的时间字符串可能没有时区，浏览器会误认为本地时间。`format.ts` 对没有 `Z`/偏移量的值补上 `Z`，按 UTC 解析后再格式化。

### 6. 角色与对象权限

UI 根据 `user.role` 决定是否显示管理入口、流转按钮、内部备注开关。但所有请求仍由后端鉴权，不能把前端当安全边界。

## 安全说明

- 当前把 token 放在 `localStorage`，实现简单，但 XSS 可以读取。生产项目更推荐：
  - BFF + `HttpOnly; Secure; SameSite` Cookie；
  - 或短期 access token 放内存，refresh token 走 HttpOnly Cookie。
- 前端没有存储密码。
- 内部备注只是 UI 隐藏，后端会在 SQL 层过滤。
- 生产部署需要为前端配置 CSP、HTTPS、静态资源缓存。

## 构建与部署

```powershell
npm run build
npm run preview
```

`dist/` 是纯静态资源，可交给 Nginx、Caddy、对象存储 + CDN。部署时：

1. 设置 `VITE_API_BASE_URL` 为后端公网地址；
2. 把前端域名加入后端 `CORS_ORIGINS`；
3. 为 SPA 配置 fallback 到 `index.html`（当前无前端路由，刷新不会 404，但以后加 Router 时需要）；
4. 不要在前端环境变量里放任何密钥。

## 进一步练习

1. 引入 React Router，让 `/tickets/:id` 可分享、可刷新。
2. 评论改为“加载更多”，支持超过 100 条。
3. 增加“指派给指定客服”之外的批量操作。
4. 用 Vitest + Testing Library 测试 `api.ts` 的刷新逻辑与登录表单。
5. 用 Playwright 覆盖“管理员创建工单 → 客服流转 → 提单人查看”的端到端流程。
6. 把 token 改为 HttpOnly Cookie + BFF，比较两种方案的取舍。
7. 增加主题切换、键盘快捷键、表格排序。
8. 用真实后端契约生成 TypeScript 类型（OpenAPI Generator），避免手写类型漂移。

## 已知边界

- 视图状态没有 URL，刷新后会回到工单列表；
- 评论一次最多加载 100 条；
- 没有前端单元测试；
- 没有组件库、国际化、暗色主题；
- 管理员不能在前端重置他人密码；
- 没有附件上传。

这些边界是刻意保留的，方便在练习中逐步补齐。

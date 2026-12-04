# 在 PyCharm 中调试 FlowDesk

本文只讲 PyCharm 的调试流程。启动入口是项目根目录的 `main.py`，它默认**不开启自动重载**，因此断点可以正常工作。

## 1. 先准备好运行环境

1. 用 PyCharm 打开项目根目录，也就是能看到 `main.py`、`app/`、`frontend/` 的那一层。
2. 配置解释器：
   `File -> Settings -> Project -> Python Interpreter`
   选择：
   `项目根目录\.venv\Scripts\python.exe`
3. 确认依赖已经安装：

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   ```

4. 确认数据库已经初始化：

   ```powershell
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m scripts.seed
   ```

## 2. 创建/检查 Debug 配置

右键项目根目录的 `main.py`，选择 **Debug 'main'**。

如果 PyCharm 没有自动创建配置，手动新建：

| 配置项 | 值 |
|---|---|
| Run/Debug Configuration 类型 | Python |
| Script path | `项目根目录\main.py` |
| Parameters | 留空（或 `--port 8001`） |
| Working directory | 项目根目录（`$ProjectFileDir$`） |
| Python interpreter | 项目 `.venv\Scripts\python.exe` |
| Environment variables | 可留空，`.env` 会自动加载 |

点击 **Debug**。控制台出现类似输出即启动成功：

```text
Uvicorn running on http://127.0.0.1:8000
```

## 3. 打断点

在 `app/` 下的代码行号左侧点击，出现红点即断点。推荐从这些位置开始：

| 目标 | 文件 | 建议断点位置 |
|---|---|---|
| 登录 | `app/services/auth.py` | `login()` 中校验密码之后 |
| 当前用户 | `app/api/deps.py` | `get_current_user()` 返回前 |
| 工单更新 | `app/services/tickets.py` | `update_ticket()` 的权限/状态判断 |
| 乐观锁冲突 | `app/services/tickets.py` | `_commit()` 的 `except StaleDataError` |
| 统一异常 | `app/api/errors.py` | `handle_app_error()` |
| 审计写入 | `app/services/audit.py` | `record()` |

## 4. 触发请求

断点只有在代码被执行时才会命中。可以用：

- 前端：另开终端执行 `cd frontend && npm run dev`，在 <http://127.0.0.1:5173> 操作；
- Swagger：打开 <http://127.0.0.1:8000/docs>，执行对应接口；
- PowerShell / curl 调用 API。

例如调试“更新工单”：

1. 在 `TicketService.update_ticket` 的权限判断处打断点。
2. 启动 Debug。
3. 在 Swagger 调用 `PATCH /api/v1/tickets/{id}`。
4. 请求进入后，PyCharm 停在断点，底部出现 **Debug** 工具窗口。

## 5. Debug 工具窗口怎么用

| 操作 | 快捷键（默认） | 用途 |
|---|---|---|
| Step Over | `F8` | 执行当前行，不进入函数 |
| Step Into | `F7` | 进入被调用函数 |
| Step Out | `Shift + F8` | 执行完当前函数并返回 |
| Resume | `F9` | 继续到下一个断点 |
| Stop | `Ctrl + F2` | 停止调试 |
| Evaluate Expression | `Alt + F8` | 查看/计算变量 |

常用区域：

- **Frames**：当前调用栈，可以点进上层函数；
- **Variables**：局部变量、`self`、请求对象、SQLAlchemy 实体；
- **Watches**：固定观察某个表达式，例如 `ticket.version`；
- **Threads**：请求运行在哪个线程/事件循环；
- **Console**：暂停时执行表达式，例如 `ticket.status`、`user.email`。

## 6. 条件断点

调试列表接口时，每个请求都可能命中，容易烦。右键红点选择 **Edit Breakpoint**，填写条件：

```python
ticket_id == 2
```

或：

```python
user.email == "admin@flowdesk.io"
```

只有条件为真才暂停。

## 7. 捕获异常

默认情况下，异常可能被 FastAPI 的异常处理器接住，断点不会停在抛出位置。

打开：

`Run -> View Breakpoints`（`Ctrl + Shift + F8`）

添加 **Python Exception Breakpoint**，选择要捕获的异常类型。例如：

- `StaleDataError`：观察乐观锁冲突；
- `IntegrityError`：观察唯一约束冲突；
- `Exception`：捕获所有未处理异常（会比较吵）。

勾选 **On raise** 可以在异常抛出的第一时间暂停。

## 8. 断点不生效时

### 8.1 检查是否开了 `--reload`

自动重载会启动子进程，PyCharm 的断点可能挂在父进程上。

- 用根目录 `main.py` 启动时默认**不重载**；
- 检查 Run Configuration 的 Parameters，不要包含 `--reload`；
- 需要热重载时用命令行 `python main.py --reload`，不要同时调试。

### 8.2 检查是否请求到了另一个进程

如果 8000 端口已经有一个旧服务在跑，PyCharm 可能启动失败，而浏览器请求仍然打到旧进程。

先检查：

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

确认对应进程是不是你要调试的 Python。可以先在旧终端 `Ctrl + C` 停掉，或者让 PyCharm 用另一个端口：

```text
--port 8001
```

然后把前端 `frontend/.env` 改成：

```env
VITE_API_BASE_URL=http://127.0.0.1:8001
```

并重启 Vite。

### 8.3 检查 Working directory

Working directory 必须是项目根目录。否则：

- `.env` 可能读不到；
- SQLite 路径会变成别的目录；
- `import app` 可能失败。

### 8.4 检查解释器

如果断点是灰色/空心，通常表示当前文件不属于 Debug 配置使用的解释器或源码根。

确认：

- 解释器是 `.venv\Scripts\python.exe`；
- 没有使用系统 Python；
- PyCharm 没有把 `app/` 单独当成项目根。

### 8.5 不要直接 Debug `app/main.py`

请 Debug 根目录的 `main.py`。`app/main.py` 是应用装配模块，不是启动脚本。

## 9. 一个完整的调试示例

目标：观察“提单人不能修改别人工单”的 404 逻辑。

1. 在 `TicketService._get_visible()` 的 `if ticket is None or not self._can_view(...)` 处打断点。
2. Debug `main.py`。
3. 用普通用户 A 登录前端，拿到工单 ID（假设是 2）。
4. 用普通用户 B 的 token 请求工单 2（或修改前端请求）。
5. 断点命中后，在 Variables 查看：
   - `user.id`
   - `ticket.requester_id`
   - `ticket.assignee_id`
6. 按 `F8` 单步，观察是否进入 `raise NotFoundError`。
7. 继续 `F9`，在浏览器看到 404 错误协议。

这比只看日志更容易理解“对象级权限”到底在哪一行生效。

## 10. 前端调试

后端 Debug 时，前端仍用普通开发模式即可：

```powershell
cd frontend
npm run dev
```

浏览器开发者工具的 Network 面板可以配合观察：

- 请求 URL、状态码；
- `Authorization` 是否存在；
- 后端返回的 `error.code` 和 `request_id`；
- 409 时前端是否重新加载。

如果只想调前端，浏览器 Sources 面板即可；PyCharm 的 JavaScript Debug 也可以连接 Chrome，但不是本项目必需。

## 11. 相关文件

- [main.py](../main.py)
- [app/main.py](../app/main.py)
- [app/services/tickets.py](../app/services/tickets.py)
- [README.md](../README.md)

# 小型全栈脚手架设计

本项目面向本地、单用户、单机应用，随附 Hello 页面、Hello API 与 SQLite 健康检查。本文记录当前的组件职责、接口和运行边界。首次使用与历次实测分别见 [README](../README.md#首次运行) 和[历史记录](history.md)。

## 定位与运行方式

FastAPI 提供 API 并托管 React SPA 的构建产物。依赖、数据库和前端产物准备好后，日常只运行一个 Python HTTP 服务。Node.js 用于前端开发、检查和构建。开发时可单独运行 Vite，经代理访问后端。相关命令见[运行指南](service.md)与[开发指南](development.md)。

## 技术选型

| 领域        | 选型                                                                            |
| ----------- | ------------------------------------------------------------------------------- |
| HTTP 与校验 | FastAPI、单 worker Uvicorn、Pydantic v2                                         |
| 数据        | SQLite、SQLAlchemy 2.0 async、aiosqlite、Alembic                                |
| 配置与日志  | TOML、`tomllib`、Loguru、FastAPI 原生 telemetry（OpenTelemetry SDK W3C 上下文） |
| 前端        | React、React Router、TypeScript、Vite、TanStack Query、Semi Design、CSS Modules |
| 接口类型    | openapi-typescript                                                              |
| 工具链      | uv、pnpm、Ruff、pytest、ESLint、Prettier、Playwright Chromium                   |

Python 和 Node.js 版本分别见 [backend/.python-version](../backend/.python-version) 与 [.node-version](../.node-version)，pnpm 版本见 [frontend/package.json](../frontend/package.json)。两份锁文件固定依赖。

## 目录结构

| 位置                                                | 职责                                                |
| --------------------------------------------------- | --------------------------------------------------- |
| [entrypoints/service.sh](../entrypoints/service.sh) | 服务控制和 Uvicorn 启动                             |
| [backend/entrypoints/](../backend/entrypoints/)     | `api.py` 暴露 ASGI app，`cli.py` 处理维护和导出命令 |
| [backend/app/](../backend/app/)                     | 应用装配、业务层、配置、数据库与 HTTP 适配          |
| [backend/migrations/](../backend/migrations/)       | Alembic 版本、升级、候选迁移生成与检查              |
| [frontend/src/](../frontend/src/)                   | 页面、组件、API 客户端、查询、样式与生成类型        |
| [frontend/scripts/](../frontend/scripts/)           | 配置读取、类型生成、构建与 E2E 工具                 |
| [scripts/](../scripts/)                             | 独立项目创建                                        |
| [configs/](../configs/) 与 [docs/](./)              | 共享配置与项目文档                                  |

默认运行产物位于 `.run/`、`.data/`、`logs/` 和 `frontend/dist/`。开发约束的入口见[根规则](../AGENTS.md#范围与指令入口)。

## 后端职责与数据库

| 层                      | 职责                                                                   |
| ----------------------- | ---------------------------------------------------------------------- |
| `routers/`              | HTTP 参数、依赖声明、调用 Service、响应映射                            |
| `services/`             | 业务规则、查询和写事务。同文件 `new_*_service` 工厂组装依赖            |
| `models/` 与 `schemas/` | 分别定义持久化结构与接口数据结构                                       |
| `infra/`                | 异步数据库、日志桥接、静态文件、HTTP 中间件和错误适配                  |
| `maintenance/`          | 数据库快照等 CLI 维护能力                                              |
| `utils/`                | 供应用和工程工具复用的标准库模块，包括路径策略、数据库锁和属性读取代理 |

依赖从 Router 指向 Service，再到数据库或外部适配。业务类通过构造参数接收依赖，FastAPI 的 Request、Depends 和响应 Schema 在边界处理。HelloService 为无状态示例，工厂缓存的实例不持有请求资源。`infra/` 可依赖配置和框架，业务与基础设施均由应用工厂或 CLI 装配。

每个请求或并发任务使用独立 AsyncSession。Service 显式管理写事务，成功提交，异常或取消时回滚。SQLite 使用本机文件系统，初始迁移只建立 Alembic 版本记录。建库和升级通过维护 CLI 显式执行。SQLite 基线、连接行为和迁移流程见[数据库指南](database.md)。

## 应用装配与资源生命周期

[application.py](../backend/app/application.py) 的 `create_app()` 统一注册中间件、错误处理与 `/api` 路由，按配置挂载 SPA。API 注册先于前端路由。配置读取使用固定代理，真实对象的加载、绑定和缓存规则见[配置约定](configuration.md#python-配置访问)。

导入应用或导出 OpenAPI 时，应用工厂可装配路由和轻量 telemetry 适配器，无需数据库连接、真实 SDK provider、日志文件或前端产物。运行时由 `lifespan` 从日志初始化开始，再进入 provider 作用域、检查所需前端和数据库、发布请求 Session 工厂。

关闭顺序为清除 Session 工厂、释放数据库引擎、释放数据库维护锁、清除并关闭 provider、等待应用阶段日志。启动失败与取消也沿作用域清理已创建的资源。进入 lifespan 前的 Uvicorn 消息保留原生控制台输出，之后由 Loguru 统一处理。后台控制台输出见[运行指南](service.md#状态日志与退出码)。

## 前端与接口契约

TanStack Query 负责服务端状态，`api/client.ts` 处理超时、取消和错误。请求与查询策略由 `src/config.ts` 维护，组件主题由 CSS 维护。Hello 页面组合示例 API 与健康检查，展示加载、失败、成功和重试。

| 方法或路径                         | 契约                                               |
| ---------------------------------- | -------------------------------------------------- |
| `GET /api/v1/hello`                | 返回 `{"message": "Hello World"}`                  |
| `GET /api/health`                  | 检查服务和实际 SQLite 连接                         |
| `/`、`/welcome`                    | Hello 页面，支持直接访问和刷新                     |
| `/docs`、`/redoc`、`/openapi.json` | 随附文档与 Schema 路径，配置决定启用状态及实际路径 |

成功响应直接返回 Schema，错误包含 `code`、`message`、`details`、`trace_id`。未知 API、缺失静态资源和已禁用的文档路径返回真实 404。SPA 回退仅适用于接受 HTML、符合页面路径条件的 GET 或 HEAD 请求。HTTP 异常头只透传 `Allow`、`WWW-Authenticate`、`Retry-After`。

正常和错误响应均携带当前服务端的 `traceparent`。有效上游上下文沿用 `trace_id`，服务端通过 OpenTelemetry SDK 创建新的 `span_id`；上游缺失或无效时由 SDK 创建新上下文。中间件将同一 `trace_id` 带入错误体与请求日志，500 处理器从请求状态恢复该上下文。响应头使用标准 W3C `traceparent`，不加 `X-Trace-ID` 或 `tracestate`。

当前基于 OpenTelemetry SDK 与 FastAPI 原生 telemetry 仅接入 W3C `traceparent` / `trace_id` 上下文：适配器每次操作读取 lifespan 内的当前作用域，避免复用已关闭的 SDK 资源；采样与采集、自动导出均固定关闭，环境白名单和隔离边界见[遥测上下文与环境隔离](configuration.md#遥测上下文与环境隔离)。

接口类型从 Pydantic Schema 经 OpenAPI 导出，再生成 TypeScript。生成与一致性检查见[开发指南](development.md#接口类型与验证)。

## 配置、访问与进程边界

`service.sh` 从 Python CLI 取得配置来源、监听地址与端口、健康检查 URL、日志路径和启停预算，在同一 PID 登记实例并 `exec` Uvicorn。后台通过 `nohup` 调用同一个前台启动路径。运维负责串行执行命令、保持单实例。数据库维护锁只约束使用同一锁机制的数据库访问。固定启动参数见[配置约定](configuration.md#uvicorn-cli-固定参数)。

`.run/` 保存实例记录与控制台日志。格式 3 记录保存 PID、系统启动时间、配置、URL、应用日志和停止期限；记录通过 pending 文件原子替换。运行文件检查所有者和 0600 权限，拒绝符号链接。身份使用 PID 和 C/UTC 系统启动时间，僵尸进程视为已退出。检查到发信号之间仍存在 PID 复用竞态，记录丢失也会影响实例发现。

后台就绪检查验证监听归属和健康 HTTP/JSON。`stop` 在校验身份后发送 SIGINT，持续等待原目标退出，即使实例记录在等待期间消失。超时不强杀，进程查询失败保留匹配记录，停止失败不继续重启。正常退出后记录可保留，确认退出后才清理匹配记录。Uvicorn 处理原生退出信号，应用阶段日志随 lifespan 收尾，Uvicorn 末尾日志没有额外排空步骤。命令和退出码见[运行指南](service.md)。

E2E 在临时项目完成构建、升级和真实浏览器流程，通过 Shell 入口启动自有服务，优先用 SIGINT 关闭。结束时仅对本次自有进程保留超时强制回收，超时仍判失败并保留诊断。测试入口和结果见[开发指南](development.md#浏览器-e2e)及[历史记录](history.md)。

## V1 范围与验收

V1 包含 Hello 示例、异步数据库访问、显式迁移与备份、服务管理、配置校验、日志与链路标识、前端托管和开发验证工具。登录、业务 CRUD、后台队列和部署编排按实际项目需要另行设计。

<!-- scaffold-only:start -->

已有项目可以沿用自身的基础设施和业务边界，具体方法见[架构对齐指南](project-alignment.md)。

<!-- scaffold-only:end -->

## 官方资料

- [FastAPI 多文件应用](https://fastapi.tiangolo.com/tutorial/bigger-applications/)与[遥测](https://fastapi.tiangolo.com/advanced/opentelemetry/)
- [SQLAlchemy asyncio](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)与[Alembic batch migration](https://alembic.sqlalchemy.org/en/latest/batch.html)
- [SQLite WAL](https://www.sqlite.org/wal.html)与[Backup API](https://www.sqlite.org/backup.html)
- [Vite 静态构建](https://vite.dev/guide/static-deploy.html)与[开发代理](https://vite.dev/config/server-options#server-proxy)
- [openapi-typescript](https://openapi-ts.dev/introduction)与[Prettier CLI](https://prettier.io/docs/cli)

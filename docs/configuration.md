# 配置审查与使用约定

## 结论与格式选择

后端和构建工具共享 [configs/app.toml](../configs/app.toml)，由 Python `tomllib` 解析，[Pydantic 模型](../backend/app/config.py)负责校验。所有字段和分组必填。缺项、未知项、错误类型和无效值会报错，`false`、`0` 与空列表保留其原义。各项取值、单位和用途见 TOML 注释。

启动和维护 CLI 通过 `--config` 选择完整文件。应用默认读取项目根的 `configs/app.toml`，相对路径从项目根解析。Shell 通过 `APP_CONFIG_FILE` 向应用传递文件路径，字段只取自所选文件。

## Uvicorn CLI 固定参数

[entrypoints/service.sh](../entrypoints/service.sh) 明确设置 Uvicorn 参数，并清除继承的 Uvicorn 环境覆盖。应用与服务入口均无 `.env` 配置来源。

| 参数         | 随附值                           |
| ------------ | -------------------------------- |
| host / port  | 127.0.0.1 / 18001                |
| 优雅关闭期限 | 10 秒                            |
| Keep-Alive   | 5 秒                             |
| backlog      | 2048                             |
| workers      | 1                                |
| 并发上限     | 不限，省略 `--limit-concurrency` |

`[service]` 中的启停等待预算供 Shell 使用，独立于 Uvicorn 的优雅关闭期限。`export-service-settings` 返回 TOML 路径、应用日志路径和两个等待预算。创建器调整生成副本的端口，隔离测试只调整临时脚本的 host 和 port。各命令何时读取 TOML，见[服务控制](service.md#服务控制)。

## Python 配置访问

| 接口                   | 职责                                                                |
| ---------------------- | ------------------------------------------------------------------- |
| `settings`             | 固定的属性读取代理。导入和 `repr` 不触发加载，访问属性时调用 getter |
| `get_settings()`       | 首次读取时按 `APP_CONFIG_FILE` 或默认路径加载并缓存真实 `Settings`  |
| `load_settings(path)`  | 单独校验文件并返回模型，不读写进程缓存                              |
| `bind_settings(value)` | 绑定真实 `Settings`，返回旧值；传 `None` 恢复未加载状态             |

普通运行模块在函数内读取 `settings` 的属性。序列化和类型检查使用真实模型。CLI 先加载再绑定，测试关闭资源后恢复旧绑定。运行中的应用保留同一份绑定。telemetry 的环境桥接与 provider 入口在函数内导入配置，以便先清理外部环境，再加载 Pydantic 和 SDK。

数据库引擎的 `database_path` 是内部操作目标。临时迁移提供绝对路径，继续使用已校验的连接设置和路径保护。在线 Alembic 要求上下文包含明确路径。普通运行连接要求数据库已经存在。实现与命令可参见[数据库指南](database.md#异步数据库调用约定)。

## 已收拢的运行参数

| 分组                    | 必填字段                                                                                                                                                                                                                                                                                                                                                                      | 使用位置                                                              |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| 根配置                  | `data_dir`, `database_filename`, `backup_directory`, `frontend_dir`, `serve_frontend`, `frontend_clean_output`, `sqlite_timeout_seconds`, `allowed_hosts`, `allowed_origins`                                                                                                                                                                                                  | 数据库、备份、前端输出和本机访问边界                                  |
| `application`           | `title`, `version`, `docs_enabled`, `redoc_enabled`, `openapi_enabled`, `docs_path`, `redoc_path`, `openapi_path`                                                                                                                                                                                                                                                             | FastAPI 标题、版本、文档路由与前端应用标识；不影响固定的 Hello 欢迎语 |
| `service`               | `startup_timeout_seconds`, `stop_timeout_seconds`                                                                                                                                                                                                                                                                                                                             | Shell 等待后台启动就绪和目标进程退出的期限，均为正秒数                |
| `database`              | `journal_mode`, `synchronous`, `pool_size`, `max_overflow`, `pool_timeout_seconds`                                                                                                                                                                                                                                                                                            | SQLite 日志与持久化模式、连接池容量和等待时间                         |
| `logging`               | `directory`, `filename`, `level`, `format`, `rotation`, `retention_days`, `compression`, `serialize`, `console`, `request_logging`                                                                                                                                                                                                                                            | Loguru 文件、等级、格式、轮转、保留、压缩、序列化与访问日志           |
| `telemetry`             | `tracing`, `metrics`, `logs`, `operation_spans`, `auto_configure`, `sampler`, `id_generator`, `sdk_disabled`, `internal_metrics_enabled`, `shutdown_on_exit`, `context`, `propagators`, `known_methods`                                                                                                                                                                       | 原生请求上下文、SDK 生命周期、传播协议与受控环境桥接                  |
| `telemetry.span_limits` | `max_attributes`, `max_events`, `max_links`, `max_span_attributes`, `max_event_attributes`, `max_link_attributes`, `max_attribute_length`, `max_span_attribute_length`                                                                                                                                                                                                        | 显式传入全部八项 SDK SpanLimits；随附值均为 0                         |
| `testing`               | `temporary_directory`, `host`, `termination_grace_seconds`, `command_timeout_seconds`, `keep_artifacts`, `browser`, `viewport_width`, `viewport_height`, `mobile_width`, `mobile_height`, `workers`, `retries`, `test_timeout_seconds`, `expect_timeout_seconds`, `action_timeout_seconds`, `navigation_timeout_seconds`, `trace`, `screenshot`, `fully_parallel`, `reporter` | 临时目录、进程预算、浏览器、视口、并行度、重试、超时和诊断产物        |

- `logging.retention_days = 0` 保留所有轮转日志。`testing.action_timeout_seconds = 0` 关闭单动作超时。时限须为有限数值。
- 文档的启用开关和必填路径派生为 `docs_url`、`redoc_url`、`openapi_url`。禁用文档功能时仍须提供路径，确保对应请求返回 404。Swagger 和 ReDoc 需要 OpenAPI。
- 日志保留时长和压缩格式由 `LoggingSettings` 派生，`compression = "none"` 派生为 `None`。Loguru 的 `backtrace`、`diagnose`、`enqueue`、`colorize` 与 `catch` 是代码中的固定属性。派生值、固定属性及 `Settings.source_file` 均不进入 TOML 字段。

## 运行路径与公开输出

数据、备份、日志与前端输出都可配置，修改数据目录时也应核对备份目录。配置校验和项目创建共用[路径策略](../backend/app/utils/path_safety.py)，比较路径前解析符号链接并统一大小写。

- 私有目录避开源码、依赖、`.run/` 和公开输出。`frontend/` 内只有 `frontend/dist/` 子树允许作为公开输出。公开输出还须避开 `private/`、默认数据目录和缓存目录，完整保护范围见路径策略。
- 自动清空只允许实际的 `frontend/dist`。其他合法输出位置使用 `frontend_clean_output = false`。数据库、数据库锁和应用日志须指向不同文件。
- `testing.temporary_directory` 是独占临时子目录的父位置，可选系统临时目录，须避开项目根、源码、`.run/` 和公开输出。E2E 与迁移开发的实际隔离方式见[开发指南](development.md#浏览器-e2e)及[数据库指南](database.md#迁移生成审查与验证)。

自定义运行目录后检查 [.gitignore](../.gitignore)。创建器只为副本补充忽略项，复制边界见[项目创建指南](project-creation.md#2-自动完成的调整)。

## 前后端配置流

| 输入                         | 用途                                             |
| ---------------------------- | ------------------------------------------------ |
| `configs/app.toml`           | Python 校验后提供给应用、维护 CLI 与本地构建工具 |
| `frontend/configs/vite.toml` | Vite 开发服务器监听和代理，前端工具独立校验      |
| `frontend/src/config.ts`     | 请求超时、查询缓存、重试和刷新                   |
| 前端 CSS                     | Semi Design 主题和组件样式                       |

Vite 与 Playwright 使用同一个 Python 校验入口。构建只将应用标题和版本注入浏览器，数据路径、日志路径和访问允许列表留在服务端和本地工具中。

Vite TOML 的 `host`、`port`、`proxy_target`、`strict_port`、`change_origin` 全部必填。`port` 为 1–65535 的整数，`proxy_target` 为无凭据的 HTTP(S) URL，`strict_port` 固定为 `true`，`change_origin` 为布尔值。改动监听端口时核对代理和后端允许来源。

服务端设置在重启后生效。修改 Vite 开发配置或应用元信息后重启 Vite。生产页面使用构建时产物，前端源码、样式或应用标识变化后重新构建。

## 遥测上下文与环境隔离

当前使用 FastAPI 原生遥测和 OTel SDK 维护请求上下文。`tracing` 为 true，`sdk_disabled` 为 false，固定 `always_off` 采样、`random` ID、`contextvars_context` 和 `tracecontext`。关闭 `metrics`、`logs`、`operation_spans`、`auto_configure`、`internal_metrics_enabled` 和 `shutdown_on_exit`。

`app` 包先移除继承的 `OTEL_*` 和 `FASTAPI_OTEL_*` 键。构建应用及初始化 provider 时，将已校验的 TOML 值桥接给以下入口。桥接只影响所在进程，已在应用导入前初始化的第三方组件需由其宿主管理。

| SDK/FastAPI 环境入口                       | TOML 字段                            | 用途                                                                 |
| ------------------------------------------ | ------------------------------------ | -------------------------------------------------------------------- |
| `OTEL_SDK_DISABLED`                        | `telemetry.sdk_disabled`             | 防止 SDK 被外部值变成 NoOp                                           |
| `OTEL_PYTHON_SDK_INTERNAL_METRICS_ENABLED` | `telemetry.internal_metrics_enabled` | 禁用 SDK 自身指标                                                    |
| `OTEL_PYTHON_CONTEXT`                      | `telemetry.context`                  | 明确支持的 contextvars 上下文实现                                    |
| `OTEL_PROPAGATORS`                         | `telemetry.propagators`              | 明确 W3C tracecontext；同时用公开 API 安装该传播器，覆盖已有模块缓存 |
| `OTEL_INSTRUMENTATION_HTTP_KNOWN_METHODS`  | `telemetry.known_methods`            | FastAPI 原生 HTTP 方法归类，列表序列化为逗号分隔值                   |
| `FASTAPI_OTEL_AUTO_CONFIGURE`              | `telemetry.auto_configure`           | 禁止自动初始化导出组件；FastAPI 参数也显式设为同一配置值             |

采样器、随机 ID 和 SpanLimits 由构造参数传入，资源名称和版本取自 `application`。SDK 资源只在 lifespan 中创建，未注册采集或导出组件。响应与日志如何关联 trace ID，见[接口契约](design.md#前端与接口契约)。

## 引导入口与迁移

旧 `configs/app.json` 需要迁移为完整的主 TOML。旧 `[vite]` 的五个字段迁到 `frontend/configs/vite.toml` 顶层，旧 `[client]` 的请求及样式设置分别迁到前端 TypeScript 和 CSS。清理旧 `[service]` 字段及 `logging.bootstrap_filename`，当前服务表只接收两个启停预算。

## 验证

配置变更时核对缺项、未知字段、错误类型、零值、访问边界与相关消费者。涉及前端注入时核对产物中的公开值。验证入口与实测证据见[开发指南](development.md#接口类型与验证)和[历史记录](history.md)。

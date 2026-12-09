# 后端与服务入口规则

适用于 `backend/` 和根目录的 `entrypoints/service.sh`。迁移另见 [migrations/AGENTS.md](migrations/AGENTS.md)，共同边界见[根目录规则](../AGENTS.md)。

## 职责与依赖

- Router 处理 HTTP、依赖声明与响应映射，并在路由与 Schema 源头声明 OpenAPI 中文元数据。Service 类接收构造参数，负责业务规则和事务。同文件的 `new_*_service` 工厂负责依赖组装；持有 `SessionDep` 等请求资源的业务工厂严禁使用 `@cache`。请求上下文和 I/O Schema 留在边界。
- `infra/` 提供通用适配，`utils/` 中项目创建器共用的工具保持标准库依赖。`application.py` 装配应用，`entrypoints/cli.py` 组装维护操作。分层和依赖方向见[设计文档](../docs/design.md#后端职责与数据库)。

## 数据库与生命周期

- 每个请求或并发任务使用独立 AsyncSession。Service 用 `async with session.begin()` 管理写事务，响应映射前显式加载所需数据。数据库连接和迁移约定见[数据库指南](../docs/database.md#异步数据库调用约定)。
- `lifespan` 负责日志、provider、前端与数据库检查和运行资源。导入应用与导出 OpenAPI 保持可独立执行，无需数据库、日志和前端产物。资源归属和关闭顺序见[设计文档](../docs/design.md#应用装配与资源生命周期)。

## 配置、日志与 telemetry

- 普通运行模块导入固定 `settings` 代理，执行时读取属性。CLI 严格加载并绑定配置，测试在资源关闭后恢复旧绑定。`telemetry/environment.py` 保持纯标准库常量，provider 入口保留函数内导入配置，确保环境清理先于配置和 SDK 加载。具体边界见[配置约定](../docs/configuration.md#python-配置访问)。
- 请求日志和错误关联基于 OpenTelemetry SDK 与 FastAPI 原生 telemetry，仅保留 W3C `traceparent` 与 `trace_id` 上下文；采样、采集与自动导出固定关闭。详见[接口契约](../docs/design.md#前端与接口契约)与[遥测配置](../docs/configuration.md#遥测上下文与环境隔离)。

## 验证

按变更选取对应后端测试，可复用 `tests/helpers.py` 的 `settings_for` 与公共 fixture。服务测试使用独立项目副本和自有进程。真实监听或信号检查受限时，记录未覆盖范围。命令见[开发指南](../docs/development.md#接口类型与验证)。

## 服务管理共同契约

Shell 负责实例记录、进程管理和启动 Uvicorn。Python 负责校验配置和装配应用。操作语义见[运行指南](../docs/service.md#服务控制)，进程和退出边界见[设计文档](../docs/design.md#配置访问与进程边界)。

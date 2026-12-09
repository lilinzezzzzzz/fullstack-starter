# 项目协作规则

## 范围与指令入口

本项目是面向本地、单用户、单机的 FastAPI + SQLite + React 脚手架，以 Hello 页面和 API 为示例。默认由 FastAPI 托管前端，Vite 用于可选开发。

修改对应范围时，读取相关目录的规则。项目入口与当前架构见 [README](README.md) 和[设计文档](docs/design.md)。

| 修改范围                 | 指令                                                                                                 |
| ------------------------ | ---------------------------------------------------------------------------------------------------- |
| 后端、CLI 与项目服务脚本 | [backend/AGENTS.md](backend/AGENTS.md)                                                               |
| Alembic 迁移与工具       | [backend/AGENTS.md](backend/AGENTS.md)、[backend/migrations/AGENTS.md](backend/migrations/AGENTS.md) |
| 前端、构建与 E2E         | [frontend/AGENTS.md](frontend/AGENTS.md)                                                             |

<!-- scaffold-only:start -->

修改创建器时参考[项目创建指南](docs/project-creation.md#维护创建器)。模板专属文档段落使用 `<!-- scaffold-only:start -->` 与 `<!-- scaffold-only:end -->` 标记裁剪边界。

<!-- scaffold-only:end -->

## 跨目录契约

- 应用和构建工具共用严格校验的 `configs/app.toml`，Vite 开发服务器读取自己的 TOML。改动配置字段时同步配置文件、校验器、文档和相关测试。具体边界见[配置约定](docs/configuration.md)。
- API 变更时核对前后端接口契约。OpenAPI Schema 变更后通过生成器更新前端接口类型。契约和命令分别见[设计文档](docs/design.md#前端与接口契约)与[开发指南](docs/development.md#接口类型与验证)。
- 数据库结构通过 Alembic 显式升级。日常数据库升级、恢复或切换前，确认操作授权并停止服务及其他数据库使用者。流程见[数据库指南](docs/database.md)。

## 运行与数据安全

服务验证使用独立临时项目、配置、数据库、端口和运行产物。运行数据、状态文件、日志、私有配置、依赖及构建产物留在 Git 之外。

## 工具与验证

使用 uv 和 pnpm，工具链版本以仓库声明及锁文件为准。从项目根目录按改动和风险选择验证，纯文档或规则变更检查格式、链接和 `git diff --check`。命令见[开发指南](docs/development.md#接口类型与验证)。

## 服务管理共同契约

`entrypoints/service.sh` 是唯一的服务入口。由调用方串行管理单实例，停止时校验目标进程身份，由 Uvicorn 负责优雅关闭。命令用法与实现细节分别见[运行指南](docs/service.md#服务控制)和[设计文档](docs/design.md#配置访问与进程边界)。

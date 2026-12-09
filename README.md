# fullstack-starter

面向本地、单用户、单机应用的 FastAPI + SQLite + React 脚手架。默认由 FastAPI 同时提供 API 和前端页面，随附 Hello 示例和数据库健康检查。

## 首次运行

准备 uv 和 pnpm。Python、Node.js 和 pnpm 版本分别见 [backend/.python-version](backend/.python-version)、[.node-version](.node-version) 和 [frontend/package.json](frontend/package.json)。Python 链接的 SQLite 需为 **3.51.3+**。系统工具与平台要求见[运行指南](docs/service.md#运行前准备)，SQLite 检查方法见[数据库指南](docs/database.md#sqlite-版本要求)。

以下命令从项目根目录运行，适用于新空库。已有库请先按[数据库指南](docs/database.md)确认维护流程。

```bash
uv sync --directory backend --frozen
pnpm --dir frontend install --frozen-lockfile
uv run --directory backend python -m entrypoints.cli doctor
uv run --directory backend python -m entrypoints.cli db-check
uv run --directory backend python -m entrypoints.cli db-upgrade
pnpm --dir frontend build
sh entrypoints/service.sh run
```

启动后访问 [http://127.0.0.1:18001/](http://127.0.0.1:18001/)，按 Ctrl+C 停止。根目录 [Makefile](Makefile) 也聚合了 `make setup`、`make doctor`、`make dev-api`、`make check` 等常用入口（`make help` 查看列表）。后台启停及排查见[服务控制](docs/service.md#服务控制)。

<!-- scaffold-only:start -->

## 基于脚手架创建新项目

[项目创建指南](docs/project-creation.md)提供创建命令、端口参数和生成后的准备步骤。

<!-- scaffold-only:end -->

## 配置文件

应用和构建工具共享 [configs/app.toml](configs/app.toml)，Vite 开发服务器使用 [frontend/configs/vite.toml](frontend/configs/vite.toml)。字段、固定的 Uvicorn 参数及配置生效方式见[配置约定](docs/configuration.md)。

## 开发与文档

需要 Vite 热更新时，按[开发指南](docs/development.md#可选-vite-开发)准备后端并启动开发服务器。修改 API Schema 后，用 `pnpm --dir frontend api:types` 更新类型。

| 任务                                          | 指南                                              |
| --------------------------------------------- | ------------------------------------------------- |
| 开发、替换 Hello 示例、检查接口类型或运行测试 | [开发与验证](docs/development.md)                 |
| 启停服务与查看日志                            | [运行与服务管理](docs/service.md)                 |
| 备份、恢复或编写迁移                          | [数据库维护与迁移](docs/database.md)              |
| 查看技术选型、代码目录和接口契约              | [当前设计](docs/design.md)                        |
| 对齐正在开发的项目                            | [已有项目架构对齐指南](docs/project-alignment.md) |
| 查询历史实测结果                              | [实现与验证记录](docs/history.md)                 |

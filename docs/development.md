# 开发与验证

从项目根目录执行下列命令。首次安装使用 [README](../README.md#首次运行) 中的版本声明和锁文件。已安装 mise 和 Corepack 时，可按项目声明选择 Node.js 和 pnpm，并打印实际的 pnpm 版本。

```bash
(cd frontend && mise exec "node@$(cat ../.node-version)" -- corepack pnpm --version)
```

## 可选 Vite 开发

停止当前服务，在 `configs/app.toml` 中将 `serve_frontend` 设为 `false`，再在两个终端分别执行。

```bash
# 终端一
sh entrypoints/service.sh run
# 终端二
pnpm --dir frontend dev
```

打开 Vite 输出的本地地址，端口以 [frontend/configs/vite.toml](../frontend/configs/vite.toml) 为准。修改后端端口时同步 `proxy_target`，修改任一访问端口时核对 `configs/app.toml` 的 `allowed_origins`。切回单服务模式时，将 `serve_frontend` 恢复为 `true`，重新构建前端并重启服务。完整配置边界见[前后端配置流](configuration.md#前后端配置流)。

## 替换 Hello 示例

后端示例由 [Router](../backend/app/routers/hello.py)、[Service](../backend/app/services/hello.py) 和 [Schema](../backend/app/schemas/hello.py) 组成，前端入口为 [WelcomePage](../frontend/src/pages/WelcomePage.tsx) 和 [ConnectionStatus](../frontend/src/components/ConnectionStatus.tsx)。

按[后端职责与数据库](design.md#后端职责与数据库)划分业务类、依赖工厂与响应映射，在 [application.py](../backend/app/application.py) 注册业务路由。新增持久化模型时维护对应的 [Alembic 迁移](database.md#迁移生成审查与验证)，更新接口类型和相关测试，并按新业务调整各级 `AGENTS.md`。

## 接口类型与验证

OpenAPI 导出无需启动服务或连接数据库。API Schema 变更后运行生成命令，检查模式发现类型过期时失败并保留原文件。

```bash
pnpm --dir frontend api:types
pnpm --dir frontend api:types:check
```

按实际变更选择后端和项目创建器检查。

```bash
uv run --directory backend ruff check --config pyproject.toml . ../scripts/create_project.py
uv run --directory backend ruff format --check --config pyproject.toml . ../scripts/create_project.py
uv run --directory backend python -m entrypoints.cli db-check
uv run --directory backend pytest
```

后端服务测试使用独立临时项目，隔离 `.run/`，测试使用临时 TOML、日志和 SQLite。`integration` 需要本机监听和信号权限。受限环境可运行 `uv run --directory backend pytest -m 'not integration'`，并记录真实启停的验证缺口。

前端检查、配置测试和生产构建使用以下命令。

```bash
pnpm --dir frontend format:check
pnpm --dir frontend lint
pnpm --dir frontend typecheck
pnpm --dir frontend test:config
pnpm --dir frontend build
```

`test:config` 检查 Vite TOML 的读取和校验。`build` 包含 TypeScript 检查，并使用主 TOML 配置的输出目录。如需验证隔离的生产构建，可走[浏览器 E2E](#浏览器-e2e)入口。

`format:check` 和 `format` 分别检查、整理前端文件、根 README、`docs/` 下全部 Markdown 和各级 `AGENTS.md`。两者共用根 `.prettierrc.toml`，同时读取 `.prettierignore` 和 `.gitignore`，排除生成类型、锁文件、依赖、构建和私有运行产物。Python 格式整理使用 `ruff format`。

## 浏览器 E2E

```bash
pnpm --dir frontend exec playwright install chromium
pnpm --dir frontend test:e2e
```

使用 `test:e2e` 入口，它执行 TypeScript 检查、临时生产构建、独立数据库升级和 Chromium 测试，并通过临时项目的 Shell 入口启动服务。直接执行 Playwright test 会绕过这套隔离。Chromium 的本机进程权限不足时，记录对应的验证限制。信号、超时和回收行为见[进程边界](design.md#配置访问与进程边界)。

需要自定义测试设置时，执行 `pnpm --dir frontend test:e2e --config /absolute/path/app.test.toml`，提供完整 TOML。成功且 `testing.keep_artifacts = false` 时清理临时产物。测试失败或该设置为 `true` 时，运行器保留并打印产物位置。

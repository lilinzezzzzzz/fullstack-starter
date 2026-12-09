.DEFAULT_GOAL := help

NODE_VERSION := $(shell tr -d '[:space:]' < .node-version)
PNPM := $(shell if pnpm --version >/dev/null 2>&1; then echo "pnpm"; elif command -v mise >/dev/null 2>&1; then echo "mise exec node@$(NODE_VERSION) -- corepack pnpm"; else echo "pnpm"; fi)
EXTRA_PY_TARGETS := $(if $(wildcard scripts/create_project.py),../scripts/create_project.py,)
CREATOR_SHELL := $(wildcard scripts/create-project.sh)

.PHONY: help setup doctor dev-config dev-api dev-web api-types api-types-check \
	db-check db-upgrade db-backup build lint format format-check test check e2e \
	run start stop restart status

help: ## 显示常用命令
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-18s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## 按锁文件安装前后端依赖
	uv sync --directory backend --frozen
	$(PNPM) --dir frontend install --frozen-lockfile

doctor: ## 只读检查运行环境、工具链与配置一致性
	uv run --directory backend python -m entrypoints.cli doctor

dev-config: ## 生成被 Git 忽略的本地 Vite 联调配置 configs/app.dev.local.toml
	uv run --directory backend python -m entrypoints.cli prepare-dev-config

dev-api: dev-config ## 以 API-only 本地配置前台启动后端，配合 Vite 热更新
	sh entrypoints/service.sh run --config configs/app.dev.local.toml

dev-web: ## 启动 Vite 前端热更新开发服务器
	$(PNPM) --dir frontend dev

api-types: ## 离线导出 OpenAPI 并更新前端 TypeScript 类型
	$(PNPM) --dir frontend api:types

api-types-check: ## 检查前端生成接口类型是否与后端 Schema 一致
	$(PNPM) --dir frontend api:types:check

db-check: ## 在独占临时库重放迁移并比对模型
	uv run --directory backend python -m entrypoints.cli db-check

db-upgrade: ## 显式升级当前配置对应的 SQLite 数据库
	uv run --directory backend python -m entrypoints.cli db-upgrade

db-backup: ## 创建并校验 SQLite 一致性快照
	uv run --directory backend python -m entrypoints.cli db-backup

build: ## 执行前端 TypeScript 类型检查与生产构建
	$(PNPM) --dir frontend build

lint: ## 检查 Shell 语法、后端 Ruff 与前端 ESLint/TypeScript
	sh -n entrypoints/service.sh
	$(if $(CREATOR_SHELL),sh -n $(CREATOR_SHELL),@true)
	uv run --directory backend ruff check --config pyproject.toml . $(EXTRA_PY_TARGETS)
	$(PNPM) --dir frontend lint
	$(PNPM) --dir frontend typecheck

format: ## 格式化后端 Python 与前端/Markdown 文件
	uv run --directory backend ruff format --config pyproject.toml . $(EXTRA_PY_TARGETS)
	$(PNPM) --dir frontend format

format-check: ## 检查后端 Python 与前端/Markdown 格式
	uv run --directory backend ruff format --check --config pyproject.toml . $(EXTRA_PY_TARGETS)
	$(PNPM) --dir frontend format:check

test: ## 运行后端 pytest 与前端单元测试
	uv run --directory backend pytest
	$(PNPM) --dir frontend test:unit

check: lint format-check api-types-check db-check ## 运行快速静态、格式、接口类型与迁移门禁
	$(PNPM) --dir frontend test:unit

e2e: ## 运行隔离生产构建与 Playwright Chromium 端到端测试
	$(PNPM) --dir frontend test:e2e

run: ## 前台启动应用服务（按 Ctrl+C 停止）
	sh entrypoints/service.sh run

start: ## 后台启动应用服务并验证健康检查
	sh entrypoints/service.sh start

stop: ## 停止当前已登记的应用服务
	sh entrypoints/service.sh stop

restart: ## 预校验配置后重启后台应用服务
	sh entrypoints/service.sh restart

status: ## 查看当前应用服务状态与健康检查
	sh entrypoints/service.sh status

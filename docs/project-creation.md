# 基于脚手架创建新项目

本指南用于从当前模板创建独立项目。调整正在开发的项目时，使用[已有项目架构对齐指南](project-alignment.md)。

## 1. 用脚本生成

在 macOS 或 Linux 上准备 uv 和 rsync。从模板根目录执行以下命令。创建器使用 `backend/.python-version` 指定的 Python，运行时依赖在生成后安装。

```bash
sh scripts/create-project.sh \
  --name my-app \
  --target-dir /absolute/path/to/my-app \
  --port 18002 \
  --vite-port 5174
```

| 参数           | 要求与含义                                                                    |
| -------------- | ----------------------------------------------------------------------------- |
| `--name`       | 必填。1–63 位小写英文字母、数字和连字符，以字母开头，连字符不能连续或位于末尾 |
| `--target-dir` | 必填。模板外尚不存在的最终目录，可含空格。相对路径从调用方工作目录解析        |
| `--port`       | 必填。后端端口，范围 1–65535                                                  |
| `--vite-port`  | 可选。省略时继承模板的 Vite 端口，须与后端端口不同                            |
| `--help`       | 查看参数说明                                                                  |

从其他目录调用时使用脚本绝对路径，含空格的路径加引号。创建器检查目标路径和端口参数。端口可用性在服务启动时检查。

## 2. 自动完成的调整

- 复制应用源码、迁移、应用指南、项目规则、生成类型和锁文件。根据忽略规则及实际配置排除数据、备份、日志、依赖、缓存和构建产物。项目根的 `.run/`、`.git/`、`.env*`、`.secrets*` 及脚手架专属资产（`scripts/`、`backend/tests/test_project_creation.py`、`docs/project-creation.md`、`docs/project-alignment.md` 与模板历史记录）固定排除。
- 校验复制边界、必需文件及禁止保留的脚手架专属路径。模板的数据、备份、日志及前端输出路径必须位于模板内，内部绝对路径转换为相对路径，并将实际运行路径写入副本的忽略规则。
- 将应用标题改为 `my-app`，包名改为 `my-app-backend` 和 `my-app-frontend`。同步 `service.port`、Vite 端口、代理和相应的允许来源。Hello 文案与 API 保留示例值。
- 重写 uv 锁文件中的本地项目名并离线校验。第三方依赖版本和前端锁文件原样保留。
- 在新项目根目录写入 `.scaffold.json` 溯源元数据（记录模板名、版本、模板 Git 提交、模板工作区脏状态与 UTC 生成时间；模板根目录非独立 Git 仓库时提交与脏状态记为 `null`），并生成只包含脚手架来源和未验证声明的初始 `docs/history.md`。
- 更新 `README.md`、`AGENTS.md` 及应用指南中的项目名与监听端口，剥离 `<!-- scaffold-only:start -->` / `<!-- scaffold-only:end -->` 标记段落和指向模板专属资源的表格条目并重对齐表格列宽。操作时以生成副本的配置和版本文件为准。

创建器拒绝覆盖已有目录、文件或符号链接。复制或配置调整失败时，只清理本次新目标。生成阶段校验路径、源树及创建所需字段，完整应用配置由 `export-settings`、测试或首次启动校验。生成后继续安装依赖、建库和构建。

## 3. 安装、验证与运行

进入生成项目，按它的 [README](../README.md#首次运行) 安装、准备空库、构建和启动。

```bash
cd /absolute/path/to/my-app
```

本例访问 `http://127.0.0.1:18002/`。通过 Hello 页面和 `/api/health` 核对服务及数据库状态，接口见[设计文档](design.md#前端与接口契约)。管理后台实例见[运行指南](service.md#服务控制)。

需要热更新时按 [Vite 开发步骤](development.md#可选-vite-开发)操作，本例 Vite 端口为 `5174`。接口类型、测试和隔离构建的命令见[开发指南](development.md#接口类型与验证)。

## 4. 建立版本库并开始业务开发

需要独立版本管理时，在新项目根目录执行以下命令。

```bash
git init
git status --short --untracked-files=all
```

检查待跟踪文件后再提交。参照[替换 Hello 示例](development.md#替换-hello-示例)开发业务功能，按需更新项目说明、设计和协作规则。生成项目的验证结果另行记录。

## 维护创建器

[create_project.py](../scripts/create_project.py) 使用 Python 标准库和 rsync，复用应用的[路径策略](../backend/app/utils/path_safety.py)。调整复制规则时核对必需文件、脚手架专属排除项、符号链接、端口联动及锁文件。改动文档中的模板专属段落时，使用成对的 `<!-- scaffold-only:start -->` 与 `<!-- scaffold-only:end -->` 标记裁剪边界，并核对生成副本的 `.scaffold.json`、初始 `docs/history.md`、本地链接与 Markdown 格式。

修改创建或复制逻辑后，从模板根目录运行定向测试。修改 Shell 入口时可用 `sh -n scripts/create-project.sh` 检查语法。

```bash
uv run --directory backend pytest tests/test_project_creation.py
```

# 数据库维护与迁移

本指南保存本脚手架的备份、恢复与迁移操作流程。命令均从项目根目录运行，并先安装后端依赖。配置字段见[配置约定](configuration.md)，检查命令见[开发指南](development.md#接口类型与验证)。

## SQLite 版本要求

Python 实际链接的 SQLite 至少为 3.51.3；本脚手架对 WAL 和 DELETE 统一使用这条完整性基线，不按发行版回补补丁放宽版本号。原因是 [WAL-reset 数据损坏修复](https://sqlite.org/wal.html#walresetbug)，并非 WAL 功能的首次支持版本。

检查 Python 使用的库，而非系统 `sqlite3` 命令版本：

```bash
uv run --directory backend python -c 'import sqlite3; print(sqlite3.sqlite_version)'
```

版本不足时，安装链接到 SQLite 3.51.3+ 的 Python 3.14 构建，再用 uv 重建后端虚拟环境；仅更新 SQLite 命令行程序不会改变 Python 链接的库。

## 数据库与备份

随附数据库是 `.data/app.sqlite3`，备份目录为 `.data/backups/`。升级、恢复或切换数据库前，先确认目标配置并停止服务及其他数据库使用者。可执行 `sh entrypoints/service.sh stop`，前台服务也可按 Ctrl+C。服务与 `db-upgrade` 共用数据库旁的维护锁，例如 `.data/app.sqlite3.lock`。锁在连接关闭后释放，运行期间保留锁文件。该机制只约束使用同一锁的本机进程。

已有库需要升级前快照时，在新增或引入 revision 前，使用和当前库版本匹配的代码备份。迁移审查和验证完成后再升级并启动。

```bash
# 已有库按需备份：在新增 revision 或切换代码之前执行；新建空库跳过
sh entrypoints/service.sh stop
uv run --directory backend python -m entrypoints.cli db-backup

# 完成迁移生成、审查与验证后，确认所有数据库使用者均已停止
sh entrypoints/service.sh stop
uv run --directory backend python -m entrypoints.cli db-upgrade
sh entrypoints/service.sh start
```

自定义数据库的维护命令在子命令前加 `--config /absolute/path/app.local.toml`。切换或重启服务时核对是否使用同一目标配置。`stop` 根据实例记录操作，备份命令不负责停服，也不持有服务/升级维护锁。

SQLite Backup API 创建一致性快照，校验文件完整性和迁移版本后打印路径。快照写入 `backup_directory` 指定的新文件。

恢复时先停止服务并按需备份当前数据库。校验候选快照完整性、版本和记录后，复制到新的数据目录，文件名与 `database_filename` 一致；修改配置文件的 `data_dir` 指向副本，审查并执行必要迁移后再启动。保留原库，确认恢复成功后再处理旧文件。

不要在应用运行时只复制主数据库作为备份，也不要手工删除活动的 WAL/SHM 文件。

## 迁移生成、审查与验证

迁移位于 [backend/migrations/](../backend/migrations/)，与对应模型变更一起交付。已交付并执行过的 revision 通过新的 revision 修正。`0001_baseline` 只建立 Alembic 版本记录。

| 命令                            | 数据库目标与结果                                                                                         |
| ------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `db-revision -m "说明"`         | 在独占临时库重放已有迁移，再比较模型，向 `backend/migrations/versions/` 写入候选迁移；没有差异时不写文件 |
| `db-revision --empty -m "说明"` | 重放已有迁移后生成手写模板，适用于数据回填及自动比较无法识别的结构变化                                   |
| `db-check`                      | 在独占临时库执行 `base → head`，再检查模型是否存在遗漏的迁移；不生成 revision，失败时返回非零退出码      |
| `db-upgrade`                    | 显式升级所选 TOML 对应的应用数据库，沿用停服和操作锁要求                                                 |

`db-revision` 与 `db-check` 校验所选 TOML，在 `testing.temporary_directory` 下重放独占临时库，结束后清理。迁移脚本应只通过 Alembic 连接处理数据库，因为临时库隔离不提供 Python 脚本沙箱。

### 1. 按需备份已有库

在新增或引入 revision 之前，按上方“数据库与备份”的命令停服并执行 `db-backup`，确认成功后保留打印的快照路径。此时库与代码的迁移版本仍匹配；新建空库跳过这一步。

### 2. 修改并导出模型

在 `backend/app/models/` 定义模型，并确保其模块由 `models/__init__.py` 导入，使所有表进入 `Base.metadata`。漏导入可能被识别为删表，必须审查。

### 3. 生成候选迁移

命令从迁移历史重建比较基线，无需先升级日常库；一次完成一份候选迁移的审查，避免并发生成。

```bash
uv run --directory backend python -m entrypoints.cli db-revision -m "add records"
```

对纯数据迁移、CHECK 表达式等未被检测的变化，显式创建手写模板并补全操作；模板中的 `pass` 不代表任务完成：

```bash
uv run --directory backend python -m entrypoints.cli db-revision --empty -m "backfill record labels"
```

### 4. 审查实际操作和版本链

确认 `down_revision` 指向预期前序、仓库只有一个 head，逐项核对以下内容。生成命令与检查命令发现多个 head 时拒绝继续；先审查分叉来源和迁移顺序，不通过 `stamp` 掩盖问题。

- 重命名是否被错误生成为删列/加列或删表/建表；旧值如何保留。
- 非空、唯一、类型及默认值变化对旧记录的影响；需要时先增加兼容结构、回填并验证，再施加约束。
- SQLite batch 重建涉及的索引、命名约束、CHECK 和已有关系是否保留。当前自动比较启用类型比较，未启用服务端默认值比较；CHECK 等变化不能只依赖自动生成和 `db-check`。
- 数据迁移使用 revision 内定义的 SQL/表结构及 Alembic 连接，避免导入未来会变化的应用 ORM 模型或业务服务。
- `downgrade()` 的真实能力。删列、回填及其他有损转换不能承诺恢复原数据；明确拒绝不支持的降级，并说明快照恢复路径。

以下两个 Alembic 原生命令只查看脚本历史；建库、升级和开发检查使用应用 CLI，以保留 TOML 与隔离边界：

```bash
uv run --directory backend alembic heads
uv run --directory backend alembic history
```

生成文件也要通过 Python 静态检查。下面的示例文件名需替换为生成命令打印的实际新文件；只整理这份候选迁移，避免改写已交付的历史文件：

```bash
migration_file='migrations/versions/0123456789ab_add_records.py'
uv run --directory backend ruff check --fix --config pyproject.toml "$migration_file"
uv run --directory backend ruff format --config pyproject.toml "$migration_file"
```

### 5. 验证空库和旧数据两条路径

先运行迁移检查和相关测试，再按[开发指南的验证命令](development.md#接口类型与验证)完成后端检查：

```bash
uv run --directory backend python -m entrypoints.cli db-check
uv run --directory backend pytest tests/test_migrations.py tests/test_database.py
```

`db-check` 验证空库重放和 Alembic 可比较的模型结构。日常库漂移、旧数据转换和降级能力需要单独取证。真实迁移历史与工具的合成回归分开验证，初始无业务表的断言只运行到 `0001_baseline`。有数据变更时补充以下检查。

- 用临时 TOML 和独占 SQLite，将数据库迁移到实际前序 revision，再插入该版本的代表性记录，包括空值、边界值及冲突候选。
- 执行新迁移，断言旧记录的标识、数量、关键值、回填结果和新约束符合预期，并核对版本；重复升级不应重复转换记录。
- 对声明支持的降级，仅在临时库验证；有损或不可降级的迁移明确记录限制，不能把 schema 降级当作原数据恢复。

### 6. 应用到日常库

审查和测试完成后，按上方“数据库与备份”的流程再次确认停服，显式升级并启动。升级前快照已在步骤 1 准备；恢复按上方的快照校验与副本数据目录流程执行。

官方能力边界见 [Alembic 自动生成说明](https://alembic.sqlalchemy.org/en/latest/autogenerate.html#what-does-autogenerate-detect-and-what-does-it-not-detect) 和 [SQLite batch migration](https://alembic.sqlalchemy.org/en/latest/batch.html)。

## 异步数据库调用约定

[数据库模块](../backend/app/infra/database.py)使用 `sqlite+aiosqlite`。AsyncEngine 按连接设置外键、锁等待、日志和持久性级别，通过 SQLAlchemy 显式发出 BEGIN，使 DDL 与 SAVEPOINT 服从外层事务。随附配置使用 WAL，写入仍受 SQLite 单写入者约束。普通连接使用 `mode=rw`，缺库时失败。

`lifespan` 在版本检查完成后进入 `session_factory_scope(engine)`。请求经 `get_session()` 获得独立 AsyncSession，退出时关闭。重复初始化或在作用域之外取会话会报错。含数据库 I/O 的代码使用 `async/await`，Service 在 `async with session.begin()` 中管理写入，序列化前显式加载所需关系。系统关闭顺序见[应用生命周期](design.md#应用装配与资源生命周期)。

迁移和备份使用各自的引擎或连接。在线 Alembic 从上下文取得绝对 `database_path`，以 `AsyncConnection.run_sync()` 桥接 DDL；临时重放只传运行目标，连接参数沿用进程配置。取消备份时等待已提交的复制完成，关闭连接并清理未返回的快照，然后传播取消。更多配置来源和权限边界见[配置约定](configuration.md#python-配置访问)。

`database.synchronous` 控制 SQLite 持久化级别，异步驱动沿用原 SQLite 文件格式。

## 模型约束与命名

索引与唯一约束的自动名称包含全部列。同一组列上的多个条件索引或表达式索引应显式命名。CheckConstraint 支持未命名建表；需要后续迁移管理时，应从首次定义起使用明确名称，例如 `CheckConstraint("quantity > 0", name="ck_items_positive_quantity")`。Alembic 的 autogenerate 不完整覆盖 CHECK 变更，必须人工审查和补齐迁移。

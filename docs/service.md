# 运行与服务管理

首次安装、建库和构建见 [README](../README.md#首次运行)。本指南的命令从项目根目录执行。

## 运行前准备

服务入口依赖 POSIX sh 和 `jq`、`ps`、`stat`、`lsof`、`curl`、`nohup` 等系统工具。数据库文件锁使用 `fcntl`，当前无原生 Windows 运行入口，实测平台见[历史记录](history.md)。从其他工作目录调用时可使用脚本绝对路径，含空格的路径需加引号。

启动前需安装依赖、显式升级数据库，并在启用前端托管时构建前端。服务在启动时检查数据库版本和所需的前端产物。已有数据库的备份、恢复和升级步骤见[数据库指南](database.md)。

## 服务控制

统一使用 [entrypoints/service.sh](../entrypoints/service.sh)。串行执行这些命令，并确保同一项目只运行一个实例。

| 命令      | 行为                                                                               |
| --------- | ---------------------------------------------------------------------------------- |
| `run`     | 前台运行，按 Ctrl+C 停止。Shell 直接 `exec` Uvicorn，使用 Uvicorn 的原生关闭流程。 |
| `start`   | 用 `nohup` 后台启动，确认监听进程和健康接口返回的 JSON 后报告成功。                |
| `status`  | 显示实例的 PID、地址、配置和日志路径，并检查监听归属与健康状态。                   |
| `stop`    | 校验 PID 和系统启动时间，发送 SIGINT，并等待原进程退出。                           |
| `restart` | 先预校验所选 TOML，停止成功后再后台启动。预校验失败时保留旧实例。                  |

```bash
sh entrypoints/service.sh start
sh entrypoints/service.sh status
sh entrypoints/service.sh restart
sh entrypoints/service.sh stop
```

新实例默认读取 `configs/app.toml`。准备另一份完整 TOML 后，可用 `sh entrypoints/service.sh restart --config configs/app.local.toml` 切换。相对路径从项目根解析。已有匹配实例时，`start` 和 `run` 直接返回 0。`status` 和 `stop` 只用已登记的实例记录，原 TOML 删除或损坏时也可执行。`restart` 省略 `--config` 时使用默认配置，在重启结束前应避免修改所选 TOML。

监听地址、端口与后台启停期限均来自 TOML 的 `service` 分组，前台 `run` 不受启停预算约束。`stop` 使用实例登记时保存的停止期限，独立于 Uvicorn 的 10 秒优雅关闭等待。停止超时后进程可能仍在关闭，Shell 回报失败并停止重启流程。固定的 Uvicorn 参数与等待期限见[配置约定](configuration.md#uvicorn-cli-固定参数)。

## 状态、日志与退出码

```text
.run/
├── instance.json          # 格式 3，保存 PID、系统启动时间、配置、地址、日志和停止期限
└── console.log            # 后台控制台输出和启动诊断
```

后台日志追加到 `.run/console.log`。应用日志路径取自 TOML 的 `logging`，也可用 `status` 查看；后台启动失败时检查这两处。管理命令成功返回 0，`status` 发现已停止时返回 3，参数错误返回 2，其他错误返回 1。管理命令被 SIGINT 或 SIGTERM 中断时分别返回 130 或 143。前台 `run` 透传 Uvicorn 的退出结果。

记录可能在服务正常退出后保留，判断存活以 `status` 的进程检查为准。`stop` 在确认原目标退出后清理匹配记录。如果启停报告记录格式过旧，使用创建该记录的版本停服后再切换。文件权限、原子写入和信号处理见[进程边界](design.md#配置访问与进程边界)。

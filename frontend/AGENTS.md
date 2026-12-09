# 前端规则

适用于 `frontend/`，并遵循[根目录规则](../AGENTS.md)。

## 页面与客户端

- 页面放在 `src/pages/`，可复用组件放在 `src/components/`，查询编排放在 `src/hooks/`。优先复用 Semi Design 组件并使用 CSS Modules。保留 `main.tsx` 中的 React 适配器初始化顺序与 `App.tsx` 的中文 locale。
- 请求统一使用 `src/api/client.ts`（`getJSON`、`requestJSON`、`sendJSON`、`requestVoid`），保留取消传播、资源清理及 `ApiError` 中的 `traceId` 与字段级 `details`。查询与重试策略放在 `src/config.ts`，写请求重试为 0。错误处理遵循[接口契约](../docs/design.md#前端与接口契约)。
- Hello 页使用真实 API 和数据库健康状态，并呈现加载、成功、失败和重试。变更交互时核对键盘操作、焦点和窄屏布局。

## 配置、构建与生成文件

- Vite 开发、构建、接口类型生成和 E2E 使用已安装的后端环境。共享配置经 Python CLI 校验，Vite 专属配置独立校验，浏览器只接收应用标题和版本。详见[配置流](../docs/configuration.md#前后端配置流)。
- 用生成器维护 `src/types/api.generated.d.ts`，中文注释直接来自后端 OpenAPI 元数据。检查模式报告过期类型并保留文件。生成和检查命令见[开发指南](../docs/development.md#接口类型与验证)。

## 验证

按变更选择静态检查、`test:unit`、构建或浏览器测试。浏览器验证使用 `test:e2e`，隔离构建输出、端口、数据库和服务。命令与产物保留方式见[开发指南](../docs/development.md#浏览器-e2e)。

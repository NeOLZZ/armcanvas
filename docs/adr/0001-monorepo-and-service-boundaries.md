# ADR-0001：采用前后端边界清晰的 Monorepo

- 状态：已接受
- 日期：2026-07-20

## 背景

ArmCanvas 需要访问本机串口、相机和 GPU，同时允许浏览器独立运行。前端不应直接了解 LeRobot 的 Python 类型和 CLI 参数。

## 决策

使用一个 Git 仓库管理 `frontend/`、`backend/`、`docs/` 和 `scripts/`，但前后端是两个独立应用：

- 前端只通过版本化 HTTP/WebSocket API 访问后端；
- 后端拥有硬件、任务、数据和 LeRobot 适配器；
- OpenAPI 是边界契约，未来由它生成 TypeScript client；
- 生产部署可以同机，也可以让浏览器和硬件主机分开。

## 影响

- 可以共享版本、文档和端到端测试，但不共享运行时代码；
- Phase 0 只实现后端核心验证，Phase 1 再建立正式 API 和 React 应用；
- 禁止前端拼装或执行 `lerobot-*` 命令。

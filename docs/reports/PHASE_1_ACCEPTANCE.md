# Phase 1 验收报告

- 日期：2026-07-20
- 状态：已通过
- 范围：工程骨架、持久化任务、纯中文环境体检和 Mock Robot

## 最终结论

Phase 1 的三项验收门全部满足：前后端可分别启动；Mock 长任务不依赖浏览器生命
周期，页面刷新后会重新订阅并补拉缺失事件；后端重启时遗留活跃任务会收敛为
`interrupted` 并释放资源锁。

页面是从“我现在该做什么”出发的中文引导：首页给出唯一当前步骤、只读环境体检、安全
Mock 入口和后续锁定步骤，而不是将 LeRobot 命令直接暴露给新手。本阶段没有打开真实
串口/相机，也没有发送电机命令。

## 验收项

| 项目 | 状态 | 证据 |
| --- | --- | --- |
| 独立 FastAPI 后端 | 通过 | 默认 `127.0.0.1:8000`，稳定 `/api/v1` 协议和中文错误码 |
| 独立 React 前端 | 通过 | 默认 `127.0.0.1:5173`，可单独构建，API 地址可配置 |
| OpenAPI 合约 | 通过 | 后端导出 schema，自动生成 TypeScript 类型，验收脚本检查过期 |
| SQLite 与迁移 | 通过 | Alembic 从空数据库创建 `jobs`、`job_events`、`resource_locks` |
| 任务状态机 | 通过 | 合法转移、终态、取消和错误收敛已测试 |
| 日志和断线补拉 | 通过 | JSONL + 单调事件序号 + WebSocket/REST `after` |
| 资源互斥 | 通过 | 同一 `mock:so101` 不能并发占用，终态后可重新创建 |
| 重启收敛 | 通过 | 活跃任务在下次启动变为 `interrupted`，过期锁释放 |
| 中文新手页面 | 通过 | 总览、环境体检、安全 Mock 全流程；通用任务页后续已由专用会话页替代 |
| CI 门禁 | 已建立 | 后端、前端与 Chromium 向导分作业运行 |

## 自动验收结果

2026-07-20 在 Ubuntu 22.04 x86_64 上运行：

```bash
./scripts/verify_phase1.sh armcanvas
```

结果：

- `pip check` 无依赖冲突；
- 后端 23 项 pytest 全部通过，Ruff 全部通过；
- OpenAPI JSON 和自动生成的 TypeScript 类型均与实现一致；
- 前端 3 项 Vitest 通过，TypeScript 严格检查和 ESLint 通过；
- Vite 生产构建通过，JS 产物约 309 kB（gzip 约 97 kB）；
- Playwright Chromium 2 条新手流程通过：只读环境体检，以及 Mock 任务刷新重连并完成。

## 本机实际观察

- 前端体检正确显示当前 Python、LeRobot、Torch/CUDA、FFmpeg、GPU 和存储；
- 只读枚举显示 2 个 USB 串口和 4 个视频节点；
- 当前用户仍缺少 `dialout` 组权限，页面将它显示为连接硬件前的提醒；
- 运行 Mock 时 `hardware_access=false`，任务事件从 1 连续到终态。

## 下一阶段边界

Phase 2 才会接入真实 SO-101：先完成型号/电压/工作区安全确认，再做串口拔插识别、
Leader/Follower profile、舵机初始化、校准、OpenCV 相机预览和遥操作。任何真实动作都必须增加
显式安全确认和 adapter 清理，不会仅把 Mock 开关改成真机。

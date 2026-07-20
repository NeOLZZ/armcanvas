# Phase 1 运行架构

## 边界

Phase 1 将 Phase 0 的只读诊断和 Mock adapter 接入了独立前后端。后端默认只监听
`127.0.0.1:8000`，前端运行在 `127.0.0.1:5173`。两者仅通过版本化 REST/WebSocket
合约协作，前端不导入 Python 实现。

```mermaid
flowchart LR
    UI[React 中文向导] -->|REST /api/v1| API[FastAPI]
    UI -->|WebSocket + after 序号| API
    API --> PROBE[只读环境/设备体检]
    API --> RUNNER[JobCoordinator]
    RUNNER --> MOCK[MockRobotAdapter]
    RUNNER --> REPO[JobRepository]
    REPO --> DB[(SQLite + Alembic)]
    REPO --> LOG[JSONL 任务日志]
```

## 请求和任务流

1. 前端用 `POST /api/v1/jobs/mock` 创建结构化任务；
2. 仓库在一个事务内写入 `queued` 任务和 `mock:so101` 资源锁；
3. coordinator 在后端线程中执行 Mock adapter，每个状态/进度同时写入 SQLite 事件和 JSONL；
4. 前端从 WebSocket 接收新事件，并保留 REST 轮询作为后备；
5. 页面刷新后按已知事件序号补拉，不把浏览器连接当作任务本身；
6. 完成、失败或取消后释放资源锁。后端非正常中断留下的活跃任务，在下次启动收敛为
   `interrupted`。

## 数据位置

| 内容 | 默认位置 | 环境变量 |
| --- | --- | --- |
| SQLite、任务日志和输出 | `~/.local/share/armcanvas` | `ARMCANVAS_DATA_HOME` |
| 下载和 Hugging Face 缓存 | `~/.cache/armcanvas` | `ARMCANVAS_CACHE_HOME` |
| 应用配置 | `~/.config/armcanvas` | `ARMCANVAS_CONFIG_HOME` |

子进程不继承 `PYTHONPATH`，也不会使用机器上其他 LeRobot checkout。

## 安全限制

- Phase 1 API 模式固定为 `mock`，`hardware_writes_enabled=false`；
- 环境体检只枚举串口和视频节点，不打开设备；
- Mock 任务参数和 UI 同时显示 `hardware_access=false`；
- 真实串口、相机、电机扭矩和运动不属于本阶段。

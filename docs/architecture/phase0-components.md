# Phase 0 组件边界

```text
armcanvas.cli
  ├── system.probe ──> compat.guard / compat.probe
  │                 └> devices.probe
  ├── adapters.mock
  └── jobs.process ──> isolated_subprocess_environment
```

## 组件职责

- `compat.guard`：在导入 LeRobot 之前审计模块 origin、editable 来源和 `sys.path`；
- `compat.probe`：报告 LeRobot 版本、Python API 模块和 CLI 入口；
- `devices.probe`：只读枚举串口和 Linux 视频节点，显式请求时才打开相机取帧；
- `adapters.lerobot`：操作白名单和结构化命令构造，不负责直接执行；
- `adapters.mock`：无硬件的确定性中文全流程；
- `jobs.process`：参数数组执行、日志读取、进程组取消；
- `system.probe`：把系统、GPU、Torch、存储、设备和 LeRobot 结果汇总为稳定报告；
- `paths`：隔离 Hugging Face、LeRobot、Torch 和 W&B 数据目录。

## Phase 1 接入点

Phase 1 的 FastAPI 层只能调用这些应用边界，不能把硬件逻辑重新写进路由。React 前端通过 OpenAPI client 获取相同的诊断结构和中文建议。

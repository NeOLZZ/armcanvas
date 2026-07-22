# Phase 2 真实硬件运行架构

> 实现已完成，按项目安排暂未运行自动或真机验收。

```mermaid
flowchart LR
    UI[中文 Phase 2 向导] --> API[FastAPI]
    API --> PROFILE[(Hardware Profile)]
    API --> CAMERA[(Camera Config)]
    API --> JOB[(Persistent Jobs / Locks)]
    JOB --> PROC[独立进程组]
    PROC --> CLI[LeRobot setup/calibrate]
    PROC --> WORKER[ArmCanvas teleop worker]
    CLI --> SERIAL[Leader/Follower Serial]
    WORKER --> SERIAL
    WORKER -->|structured telemetry| JOB
    API --> PREVIEW[Explicit MJPEG preview]
    PREVIEW --> VIDEO[/dev/video*]
```

## 安全门

1. Hardware Profile 必须先选择 Standard/Pro，并完成工作区、断电接线、版本对应电压和物理断电四项确认；
2. Leader/Follower 必须使用不同 `/dev/*` 节点；
3. Profile 会保存可用的 USB 序列号；实时 preflight 优先按序列号重映射节点，再确认两者存在且可读写；
4. 后端必须用 `dev_hardware.sh ... --confirm-real-hardware` 显式启动硬件模式；
5. 每次写入或运动前，页面要求另一次本次确认。

## 交互任务

子进程输出读取器支持没有换行的 Python `input()` prompt。后端把官方英文提示分类为：

- 只连接指定舵机；
- 把机械臂放到行程中点；
- 记录所有关节的完整行程；
- 使用旧校准或重新校准。

任务进入 `waiting_for_user`，前端只能提交枚举动作。断线后仍可通过任务事件序号恢复。

真实命令先经过 `exec_guard` 再 `execve` 到 LeRobot。Ubuntu/Linux 下 guard 在 exec 前设置
parent-death signal；后端异常退出时硬件进程会收到 `SIGINT`。正常关闭和页面“安全停止”仍由
任务协调器向整个独立进程组依次发送 `SIGINT`、`SIGTERM`、`SIGKILL`，并释放串口资源锁。

## 相机

- 环境体检只枚举节点；
- 存在 `/dev/v4l/by-id/*` 时优先保存稳定链接，否则回退到 `/dev/videoN`；
- 保存 Camera Config 不打开设备；
- 取帧探测和 MJPEG 预览必须由用户显式点击；
- 同一节点同时只允许一个 ArmCanvas 预览，断开时在 `finally` 中释放 `VideoCapture`。

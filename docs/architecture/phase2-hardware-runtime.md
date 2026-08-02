# Phase 2 真实硬件运行架构

> 实现已完成，按项目安排暂未运行自动或真机验收。

```mermaid
flowchart LR
    UI[中文 Phase 2 向导] --> API[FastAPI]
    API --> PROFILE[(Hardware Profile)]
    API --> CAL[(Validated Calibration Files)]
    API --> CAMERA[(Camera Config)]
    API --> JOB[(Persistent Jobs / Locks)]
    JOB --> PROC[独立进程组]
    PROC --> CLI[LeRobot motor setup]
    PROC --> WORKER[ArmCanvas numeric calibration / teleop worker]
    CLI --> SERIAL[Leader/Follower Serial]
    CAL --> CLI
    WORKER --> SERIAL
    WORKER -->|structured telemetry| JOB
    API --> PREVIEW[Explicit MJPEG preview]
    PREVIEW --> VIDEO[/dev/video*]
```

## 安全门

1. Hardware Profile 固定为 SO-101 Pro，并完成工作区、断电接线、Leader 5V / Follower 12V 和物理断电四项确认；
2. Leader/Follower 必须使用不同 `/dev/*` 节点；
3. Profile 会保存可用的 USB 序列号；实时 preflight 优先按序列号重映射节点，再确认两者存在且可读写；
4. `start.sh` 和 `dev.sh` 只启动真实硬件模式，具体动作仍由网页逐次确认；
5. 每次写入或运动前，页面要求另一次本次确认。

## 配置与校准恢复

- Hardware Profile 创建按 Leader/Follower USB 序列号对执行复用；历史重复 UUID 在列表中合并为一个可改名配置，相机与采集配方按等价 Profile 汇总；
- 校准状态以 `HF_LEROBOT_HOME` 下经过结构校验的 LeRobot JSON 为真值，不以最近任务的终态为真值；
- 启动时会扫描相同 USB 序列号对应的历史 Profile，并把最新有效文件原子复制到当前 Profile 的 LeRobot 路径；
- 已保存文件之后发生的失败、取消或后端中断只表示最近一次尝试没有完成，不撤销原有校准；
- 有效校准同时证明该角色的舵机 ID 已可通信，因此不会再次强迫用户执行 ID 初始化。

## 交互任务

子进程输出读取器支持没有换行的 Python `input()` prompt。后端把官方英文提示分类为：

- 只连接指定舵机；
- 数值校准实时读取原始位置；
- 记录五个限位轴的 A/B 端点并按环形坐标计算中心；
- 保存后执行小幅运动验证。

任务进入 `waiting_for_user`，前端只能提交枚举动作。断线后仍可通过任务事件序号恢复。

真实命令先经过 `exec_guard` 再 `execve` 到 LeRobot。Ubuntu/Linux 下 guard 在 exec 前设置
parent-death signal；后端异常退出时硬件进程会收到 `SIGINT`。正常关闭和页面“安全停止”仍由
任务协调器向整个独立进程组依次发送 `SIGINT`、`SIGTERM`、`SIGKILL`，并释放串口资源锁。

## 相机

- 环境体检只枚举节点；
- 存在 `/dev/v4l/by-id/*` 时优先保存稳定链接，否则回退到 `/dev/videoN`；
- 保存 Camera Config 不打开设备；
- 取帧探测由用户显式点击；已确认启动的遥操作会话会自动打开所选 MJPEG 实时画面；
- 同一节点同时只允许一个 ArmCanvas 预览，断开时在 `finally` 中释放 `VideoCapture`。

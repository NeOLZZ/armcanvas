# 兼容矩阵

最后更新：2026-07-22。只有带验收报告的项目可视为通过；“已实现”不等于已经验证。

| 组件 | 目标 / 固定版本 | 状态 | 说明 |
| --- | --- | --- | --- |
| Ubuntu x86_64 | 22.04 / 24.04 | Phase 0 环境已验收；完整闭环待验收 | v0.1 首发平台 |
| Python | 3.12 | Phase 0 已验收 | 使用 ArmCanvas 独立 conda 环境 |
| LeRobot | `>=0.6.0,<0.7.0` | v0.6.0 探针已验收，Phase 2–6 适配待统一验收 | 固定官方 commit `30da8e687a6dfc617fcd94afc367ac7071c376ce` |
| SO-ARM101 Pro | Leader 5V / Follower 12V | 已实现，待真机验收 | 含电压、安全门、初始化、双端点数值校准、遥操作、采集、回放与推理 |
| LeRobotDataset v3 | 本地采集、恢复、质检、派生 | 已实现，待数据验收 | 不直接修改未知 schema |
| ACT 单 GPU | 本地训练与检查点恢复 | 已实现，待 GPU 闭环验收 | 其他策略仅在依赖探针通过后开放 |
| 普通 USB 相机 | OpenCV / V4L2 | 已实现，待相机验收 | 优先稳定 `/dev/v4l/by-id` |
| Intel RealSense | LeRobot `intelrealsense`，RGB/Depth | 已实现，待实机验收 | 可选 `pyrealsense2`；按序列号绑定 |
| Orbbec | RGB/UVC | 已实现，待实机验收 | LeRobot v0.6 无原生深度适配器，深度会被阻止 |
| NVIDIA Jetson | aarch64 | 指南与诊断已实现，待 HIL | PyTorch/CUDA 需匹配 JetPack/L4T |
| SO-ARM100 / 其他机械臂 | 后续扩展 | 未承诺 | 当前 API profile 只接受 SO-ARM101 |
| 浏览器 | Chromium | Phase 1 流程已验收，后续流程待统一验收 | Firefox/Safari 尚未列入首发证据 |

Phase 0 证据见 [Phase 0 验收报告](reports/PHASE_0_ACCEPTANCE.md)，Phase 1 证据见 [Phase 1 验收报告](reports/PHASE_1_ACCEPTANCE.md)。Phase 2–6 当前必须结合各阶段待验收清单和 [HIL 清单](../tests/hil/CHECKLIST.md)理解。

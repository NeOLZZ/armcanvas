# 兼容矩阵

最后更新：2026-07-20

| 组件 | Phase 0/1 目标 | 状态 | 说明 |
| --- | --- | --- | --- |
| 操作系统 | Ubuntu 22.04 x86_64 | 已通过 | 实测 Ubuntu 22.04.5 LTS，Linux 6.8 x86_64 |
| Python | 3.12 | 已通过 | 实测 3.12.13，独立 conda 环境 `armcanvas` |
| LeRobot | 官方 tag v0.6.0 | 已通过 | 非 editable 安装，commit `30da8e687a6dfc617fcd94afc367ac7071c376ce` |
| PyTorch | 由 LeRobot v0.6.0 解析 | 已通过 | PyTorch 2.11.0、torchvision 0.26.0、CUDA runtime 13.0 |
| GPU | NVIDIA RTX 3060 Laptop 6 GiB | 已通过 | CUDA 可用；ACT 从小 batch 开始，大型 VLA 不作为本机首发承诺 |
| SO-ARM101 | Leader/Follower | 接口边界已确认，未动作 | Phase 0 不发送电机命令 |
| SO-ARM100 | 教程兼容目标 | 未验证 | v0.2 再加入硬件回归 |
| 普通 USB 相机 | OpenCV/V4L2 | 枚举已通过，取帧未执行 | 发现 4 个视频节点；取帧必须由用户显式运行 |
| RealSense/Orbbec | 后续版本 | 未验证 | 不属于 v0.1 首发范围 |
| LeRobot 0.4.x | 不支持 | 明确隔离 | 仅作为已有教程环境保留 |
| Node.js / npm | 22.22.3 / 12.0.1 | 已通过 | React 19 + TypeScript 5.9 + Vite 8 |
| Chromium | Playwright 1.61.1 | 已通过 | 2 条新手端到端流程通过 |

## 当前设备提示

- 已识别两块 CH343/CH346 系列 USB 串口控制板：`/dev/ttyACM0`、`/dev/ttyACM1`；
- 当前用户不在 `dialout` 组，两块控制板暂不可读写；
- 发现集成相机和 USB 相机各两个 V4L2 节点，节点权限检查通过；
- Phase 0/1 坚持只读验证，未打开相机、未连接舵机总线、未让机械臂运动。

精确依赖和探针结果见 [Phase 0 验收报告](reports/PHASE_0_ACCEPTANCE.md)，Web 与任务系统结果见
[Phase 1 验收报告](reports/PHASE_1_ACCEPTANCE.md)。

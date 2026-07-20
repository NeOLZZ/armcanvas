# Phase 0 验收报告

- 日期：2026-07-20
- 状态：已通过（真实硬件动作不属于本阶段）

## 最终结论

Phase 0 验收门已满足。ArmCanvas 在自己的 Python 3.12 conda 环境中使用官方
LeRobot v0.6.0，导入位置位于该环境的 `site-packages`，没有解析或复用用户已有的
LeRobot 源码目录。中文 Mock 流程完成从环境检查到评估的 10 个阶段，整个过程没有
打开相机、打开串口或发送电机命令。

## 验收项

| 项目 | 状态 | 证据 |
| --- | --- | --- |
| 独立 Python 3.12 环境 | 通过 | `armcanvas`：Python 3.12.13、FFmpeg 7.1.1 |
| 官方 LeRobot v0.6.0 | 通过 | 官方 Git tag，精确 commit 见下文 |
| 不解析到用户已有 checkout | 通过 | guard 自动测试 + doctor origin |
| 串口只读枚举与权限诊断 | 通过，有提示 | 找到 2 个 USB 串口，准确提示缺少 `dialout` 权限 |
| OpenCV 视频节点枚举 | 通过 | 找到 4 个 `/dev/video*` 节点；未主动取帧 |
| Mock 完整流程 | 通过 | 10 个中文阶段，未访问真实硬件 |
| 子进程取消与进程组回收 | 通过 | `SIGINT` 后状态收敛为 `cancelled`，无残留进程 |
| Python API/CLI 边界 | 已决策 | ADR-0004 |
| Seeed 教程差异记录 | 已完成 | `docs/research/SEEED_COMPATIBILITY_NOTES.md` |
| LeLab 差异化复核 | 已完成 | `docs/research/LELAB_GAP_ANALYSIS.md` |

## 已验证版本

| 依赖 | 实测版本 |
| --- | --- |
| Ubuntu | 22.04.5 LTS x86_64 |
| Python | 3.12.13 |
| LeRobot | 0.6.0 |
| LeRobot Git commit | `30da8e687a6dfc617fcd94afc367ac7071c376ce` |
| PyTorch / torchvision | 2.11.0 / 0.26.0 |
| CUDA runtime / GPU | 13.0 / NVIDIA GeForce RTX 3060 Laptop GPU 6 GiB |
| FFmpeg | 7.1.1 |
| NumPy / OpenCV | 2.2.6 / 4.13.0.92 |
| pyserial | 3.5 |

本次验收环境中的 LeRobot `direct_url.json` 指向
`https://github.com/huggingface/lerobot.git`、requested revision `v0.6.0`；仓库依赖现已
进一步锁到该 tag 对应的上述 commit。它是安装到
`/home/zzl/miniforge3/envs/armcanvas/lib/python3.12/site-packages` 的普通 wheel，不是
editable install。

## 能力边界验证

- 12 个官方 CLI 入口均存在；除交互式 `lerobot-find-port` 外，其余 11 个入口的
  `--help` 均正常返回；
- `lerobot-find-port` 不解析 `--help`，会直接进入“拔线后按回车”的交互流程，因此
  ArmCanvas 不会用它做自动探测；
- 机器人、遥操作器、相机和 LeRobotDataset 的 Python 模块均可发现；
- 舵机初始化、校准、遥操作和采集优先使用 Python API 状态机；训练初期使用受控 CLI；
- CLI 只允许白名单操作、参数数组和 `shell=False`，长任务在独立进程组运行。

## 自动验收结果

2026-07-20 运行：

```bash
./scripts/verify_phase0.sh armcanvas
```

结果：`pip check` 无依赖冲突，16 项 pytest 全部通过，Ruff 全部通过，doctor 返回成功，
Mock 10 阶段完成，任务取消 smoke test 返回 `cancelled`。本地详细诊断保存在被 Git 忽略的
`phase0-report.json`，避免把机器路径和设备序列号提交到仓库。

## 已知限制与下一步前置条件

- 当前用户 `zzl` 不在 `dialout` 组，进入真实硬件阶段前需执行
  `sudo usermod -aG dialout "$USER"`，然后完整注销并重新登录；ArmCanvas 不会自动提权；
- 两块 USB 控制板虽已枚举，但 Phase 0 没有打开串口，尚未绑定 Leader/Follower；
- 四个视频节点虽可访问，但尚未显式取帧，分辨率、帧率和节点对应关系留给相机向导；
- 校准、遥操作、采集和训练只验证了软件入口与集成边界，真实闭环从 Phase 2/3 开始；
- 软件取消不等于安全急停，真实运动阶段仍需物理断电手段和适配器清理逻辑。

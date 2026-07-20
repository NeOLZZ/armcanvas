# ArmCanvas

ArmCanvas 是一个面向 LeRobot 机械臂新手的纯中文可视化工作台。目标是把环境检查、硬件配置、校准、遥操作、数据采集、数据质检、训练和评估组织成可理解、可恢复、可复现的引导流程。

> 当前状态：Phase 1 已完成。已可使用纯中文 Web 总览、环境体检、任务中心和 Mock Robot；真实硬件设置将在 Phase 2 开放。

## 为什么要做

现有工具已经能完成 LeRobot 的核心操作，但新手仍需要理解大量命令、参数、目录和硬件约束。ArmCanvas 的重点不是再包装一遍命令，而是回答四个问题：

1. 我现在为什么要做这一步？
2. 系统检测到了什么？
3. 我接下来应该做什么？
4. 出错后如何安全恢复？

## 现在可以体验

- 首页以“现在做什么”为主线的中文新手路线；
- 只读检查 Python、LeRobot、Torch/CUDA、GPU、FFmpeg、存储、串口和视频节点；
- 不接真实硬件的中文 Mock 校准→遥操作→采集→训练→评估流程；
- 可持久化的任务状态、日志、资源锁、安全停止和刷新重连；
- 后端重启后将遗留任务标记为 `interrupted`，不伪装成完成；
- OpenAPI 生成的 TypeScript 合约、数据库迁移、自动测试和 GitHub Actions CI。

## 快速开始

需要 conda、Node.js 22 和 npm。首次创建项目专属环境：

```bash
./scripts/bootstrap_phase1.sh armcanvas
```

同时启动前后端：

```bash
./scripts/dev.sh armcanvas
```

浏览器打开 <http://127.0.0.1:5173>。API 文档位于
<http://127.0.0.1:8000/api/docs>。如果需要分开启动：

```bash
./scripts/dev_backend.sh armcanvas
./scripts/dev_frontend.sh
```

运行包含 Chromium 真实浏览器流程的完整验收：

```bash
./scripts/verify_phase1.sh armcanvas
```

## 安全边界

- 本项目不会读取或复用用户主目录中已有的 LeRobot 源码 checkout；
- 如果 Python 将 `lerobot` 解析到 `~/lerobot` 或配置的禁止目录，启动检查会失败；
- Phase 1 的页面和 Mock 流程不会连接串口、打开相机或发送电机命令；
- 相机实际取帧必须由用户显式传入 `--test-camera`；
- 软件停止不能替代物理急停或断电装置。

详细规划见 [PROJECT_PLAN.md](PROJECT_PLAN.md)，Phase 1 结果见
[docs/reports/PHASE_1_ACCEPTANCE.md](docs/reports/PHASE_1_ACCEPTANCE.md)。

## 开源说明

ArmCanvas 是社区项目，与 Hugging Face、LeRobot、Seeed Studio 没有官方隶属关系。LeRobot 是 Hugging Face 的开源项目；SO-ARM 系列来源于相应硬件开源生态。

许可证：Apache-2.0。

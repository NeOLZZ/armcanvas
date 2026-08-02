# ArmCanvas

[English](README.en.md) · [项目规划](PROJECT_PLAN.md) · [兼容矩阵](docs/compatibility.md) · [安全政策](SECURITY.md)

ArmCanvas 是一个面向 LeRobot 机械臂新手的纯中文、前后端分离式可视化工作台。它把环境体检、接线与供电、舵机初始化、校准、遥操作、数据采集、Episode 质检、训练和模型推理组织成可理解、可恢复、可复现的引导流程。

> 当前状态：Phase 0–1 已验收；Phase 2–6 的计划功能已进入实现候选，按开发约定尚未执行统一软件或真机验收。当前产品只提供真实硬件模式，任何动作仍需在对应网页完成安全确认。

ArmCanvas 是独立社区项目，与 Hugging Face、LeRobot、Seeed Studio、Intel 或 Orbbec 没有官方隶属关系。项目不会读取或复用 `~/lerobot` 源码 checkout；LeRobot 来自 ArmCanvas 专属环境中锁定的官方版本。

## 核心能力

- 全中文的新手路线：每一步说明为什么做、检测到了什么、下一步是什么、怎样算完成；
- SO-ARM101 Pro 的 Leader 5V / Follower 12V 安全门、USB 串口指纹、舵机 ID 初始化、双端点数值校准和带实时画面的遥操作；
- OpenCV、Intel RealSense 彩色/深度流，以及 Orbbec RGB/UVC 模式的发现、取帧和预览；
- Leader 遥操作 Follower 的同步数据采集；空格键明确开始/结束 Episode，并支持丢弃重录、恢复和停止收尾；
- 视频与关节时间线同步质检、标签、派生数据集和受安全门保护的真机回放；
- ACT 优先的策略目录、训练资源预检、日志、指标、检查点、恢复、模型资产和真机推理；
- Jetson 识别、USB 拓扑/USBFS/带宽提示，以及不包含数据库和已知密钥的脱敏诊断包；
- 持久化任务、资源锁、进程组停止、刷新重连和后端重启后的中断恢复。

## 支持边界

| 能力 | 当前支持级别 |
| --- | --- |
| Ubuntu x86_64 + SO-ARM101 + OpenCV | 首发目标，待统一验收 |
| LeRobot | 锁定官方 v0.6.0 对应 commit；支持范围 `>=0.6.0,<0.7.0` |
| Intel RealSense | 使用 LeRobot `intelrealsense` 后端；需可选 SDK，待实机验收 |
| Orbbec | RGB/UVC；LeRobot v0.6 无原生 Orbbec 深度适配器，深度采集会被阻止 |
| NVIDIA Jetson | 可识别并提供安装/资源指引；当前标记为“已有文档，待实机验收” |
| SO-ARM100 / 其他机械臂 | 架构预留，尚未承诺 |

完整说明见 [兼容矩阵](docs/compatibility.md)和[已知问题](docs/releases/known-issues.md)。

## 安装

准备 Ubuntu、Miniforge/Miniconda、Git、Node.js 22 和 npm。请创建独立环境，不要继续使用已有 `lerobot` 环境：

```bash
git clone https://github.com/NeOLZZ/armcanvas.git
cd armcanvas
./scripts/install.sh --env armcanvas
./scripts/start.sh --env armcanvas
```

统一启动脚本会直接启用真实硬件能力，不再显示模式选择。供电、工作区和物理断电确认放在初始化、校准等具体网页中，确认前不会执行动作。脚本会同时管理前后端，按 `Ctrl+C` 会一起停止，不会残留 Vite 或 API 进程。浏览器打开 <http://127.0.0.1:4173>，API 文档位于 <http://127.0.0.1:8000/api/docs>。

需要 RealSense 时显式安装可选依赖：

```bash
./scripts/install.sh --env armcanvas --with-realsense
```

开发模式可运行 `./scripts/dev.sh armcanvas`，前端地址为 <http://127.0.0.1:5173>。安装器不会启用真实硬件写入。

前后端分机或局域网访问需要显式设置 `VITE_API_BASE_URL`、`ARMCANVAS_ALLOWED_ORIGINS` 并用 `--host` 启动。当前版本没有多用户认证，只能在可信局域网与防火墙保护下使用，不能直接暴露到公网。

## 第一次使用

1. 在“环境体检”处理失败项；
2. 在“硬件设置”核对 SO-101 Pro 的 Leader 5V / Follower 12V 供电，再绑定 Leader/Follower；
3. 按页面完成单舵机初始化和双臂校准；数值辅助校准会记录除 `wrist_roll` 外五个限位轴的两个端点，按 12 位环形编码自动计算中心，第 5 轴固定使用 `0～4095` 全量程；
4. 在“相机设置”选后端、设备、分辨率和深度流并执行取帧；
5. 先在实时画面的遥操作会话中确认方向和工作区，再创建 5 个 Episode 的入门采集配方；采集时按空格开始一段，再按空格结束并保存；
6. 完成全部 Episode 质检后再启动 ACT 训练；
7. 在“推理”页选择训练好的模型和任务，确认物理断电准备就绪后，让模型驱动 Follower 执行任务。

示例配置位于 [examples](examples/)，它们用于解释字段，推荐仍在页面内创建。

## 真机安全

软件停止不能替代物理急停或断电。确认电压、接线、机械限位、工作区和旁观人员安全后，才可运行：

```bash
./scripts/start.sh --env armcanvas
# 开发模式：./scripts/dev.sh armcanvas
```

- SO-101 Pro 的 Leader 必须使用 5V，Follower 必须使用 12V；
- Token 不进入数据库、诊断包或结构化日志；
- 只有显式预览和已启动的遥操作会话会打开相机，真实动作需要后端模式与本次页面确认双重门；
- 不要通过公网直接暴露当前单用户本地 API。

## 数据、升级与排障

默认数据位于 `~/.local/share/armcanvas`，缓存位于 `~/.cache/armcanvas`，配置位于 `~/.config/armcanvas`。升级脚本会先备份 SQLite 和产物清单：

硬件配置会按 Leader/Follower USB 序列号复用，历史重复项只显示为一个配置并可在“硬件设置”直接改名；旧配置下的相机和采集配方仍可继续使用。LeRobot 校准 JSON 保存在
`~/.local/share/armcanvas/lerobot/calibration`，程序重启时会重新校验；同一套物理硬件曾经产生的旧配置 UUID
不会导致重复校准。失败或中断的重新校准尝试只保留为任务记录，不会覆盖仍然有效的校准文件。工作区、供电和物理断电等安全确认仍需每次操作重新确认。

```bash
# 先停止 ArmCanvas 和所有运行中的任务
./scripts/upgrade.sh --env armcanvas
```

遇到问题时，在“设置”页查看平台和 USB 诊断，并生成脱敏 ZIP。分享前仍请人工检查。参见 [故障排查](docs/troubleshooting.md)。

## 参与开源

请先阅读 [贡献指南](CONTRIBUTING.md)、[行为准则](CODE_OF_CONDUCT.md)和[安全政策](SECURITY.md)。发布流程见 [发布清单](docs/releases/release-checklist.md)，真实硬件结果记录到 [HIL 清单](tests/hil/CHECKLIST.md)。

许可证：[Apache-2.0](LICENSE)。

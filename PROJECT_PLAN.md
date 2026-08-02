# ArmCanvas 项目规划

> Visual workflows for robot learning. 让机械臂从开箱、校准到数据和模型，都在一张可视化工作台上完成。

- 文档状态：Phase 0、Phase 1 已验收；Phase 2～Phase 6 已实现、待统一验收
- 规划日期：2026-07-20
- 项目目录：`/home/zzl/armcanvas`
- 建议仓库名：`armcanvas`
- 首发定位：面向 LeRobot + SO-ARM100/SO-ARM101 的前后端分离式本地 Web 工作台

## 1. 先给结论

项目采用全新、独立的代码库，不读取、不修改、不导入 `/home/zzl/lerobot` 中的任何内容。ArmCanvas 自己管理运行环境，通过锁定版本的官方 `lerobot` Python 包或官方发布标签获得上游能力，并通过兼容适配层调用它。

第一阶段不重写 LeRobot 的硬件驱动、数据格式和训练算法。我们要解决的问题是：把复杂、易错、需要反复拼命令的流程，变成有安全提示、自动诊断、可恢复、可复现的图形化工作流。

最终 v1.0 覆盖教程的完整使用链路：

1. 环境和硬件准备检查；
2. 舵机识别、ID/中位配置与整臂校准；
3. Leader/Follower 端口绑定和遥操作；
4. OpenCV、RealSense、Orbbec 相机发现、配置与预览；
5. 本地或 Hugging Face Hub 数据采集、暂停/重录/恢复；
6. 数据集查看、质量标记、回放；
7. 策略训练、检查点、资源监控；
8. 模型推理、真机任务执行和推理数据记录；
9. 面向常见故障的诊断报告和修复指引。

## 2. 项目名称

### 正式建议：ArmCanvas

- 产品名称：ArmCanvas（界面不展示中文副标题）
- GitHub 仓库：`armcanvas`
- 一句话介绍：`A visual, reproducible workbench for LeRobot hardware, data, training, and evaluation.`
- 中文介绍：`面向 LeRobot 的可视化、可恢复、可复现机械臂实验工作台。`

选择这个名称的原因：

- `Arm` 直接说明首发对象是机械臂；
- `Canvas` 表达用户在统一界面组织设备、相机、采集任务、数据集和训练运行；
- 不把产品永久绑定在 SO-ARM 上，未来可以扩展其他 LeRobot 机器人；
- 不使用 “Official” 等措辞，避免让社区误以为是 Hugging Face 官方产品；
- 截至 2026-07-20，GitHub 仓库名精确搜索未发现同名项目，PyPI 与 npm 的 `armcanvas` 也未被注册。名称可用性不等于商标可用性，正式发布前还要再做一次商标、域名、组织名和社交账号核验。

## 3. 立项前必须知道的事实

Hugging Face 已经维护官方项目 [LeLab](https://github.com/huggingface/leLab)。它同样提供校准、遥操作、录制、训练、推理、回放和上传等 Web 能力。因此，ArmCanvas 如果只做“把 CLI 命令变成按钮”，没有足够的开源价值。

ArmCanvas 的差异化必须落到以下方面：

| 方向 | ArmCanvas 的明确差异 |
| --- | --- |
| 初学者流程 | 以 Seeed SO-ARM 教程为蓝本，提供中文优先的逐步向导、接线/电压确认、上下文解释和检查点 |
| 环境诊断 | 自动检查 OS、Python、LeRobot、Torch/CUDA、FFmpeg、GPU、串口权限、USB 带宽、相机后端和 Hub 登录状态 |
| 前后端分离 | 前端和硬件主机后端通过版本化 REST/WebSocket API 通信，可在局域网内分开部署 |
| 可复现性 | 每次操作保存解析后的配置、依赖版本、设备映射、命令快照、日志和产物清单 |
| 长任务 | 校准、录制、训练、上传、推理统一建模为持久化任务，可取消、恢复、重连和追踪 |
| 数据服务 | 不止“录完即上传”，还提供本地数据目录、episode 质检、筛选、派生数据集和训练前体检 |
| 上游兼容 | 用适配器隔离 LeRobot 版本变化，显示兼容矩阵，不要求用户持有某个源代码 checkout |
| 开源扩展 | 硬件、相机、策略和诊断规则采用插件式注册表，为更多机器人和训练后端预留边界 |

项目不会复制 LeLab 代码。实现前可以把 LeLab 当作竞品和上游生态参考，但 ArmCanvas 保持独立设计、独立测试和清晰的非官方声明。

## 4. 目标用户与成功标准

### 4.1 目标用户

1. 第一次使用 SO-ARM100/SO-ARM101，不熟悉 Linux、串口或命令行的个人用户；
2. 需要重复采集多批数据、训练多个实验的学生和研究人员；
3. 在一台带 USB 设备的主机上运行后端、通过另一台电脑浏览器操作的实验室；
4. 希望基于 LeRobot 增加新硬件、新相机或训练策略的开源开发者。

### 4.2 核心成功标准

- 完成一次安装后，普通用户不再需要手工拼接 LeRobot CLI 参数；
- 从设备检测到完成首个 5-episode 本地数据集，所有必需步骤都能在 UI 中完成；
- 每次运行都能回答“使用了哪台设备、哪些相机、哪个版本、哪些参数、输出在哪里”；
- 浏览器刷新或前端断线不会杀死后台录制/训练任务；
- 高风险动作必须经过安全确认，异常退出时后端尽最大努力停止任务并释放设备；
- 在完全没有 `/home/zzl/lerobot` 的干净环境中仍可安装、测试和运行；
- v1.0 可以从数据采集一路完成 ACT 训练和真机推理，并能扩展教程列出的其他策略。

## 5. 独立性定义（硬性约束）

“不依赖 `/home/zzl/lerobot`”具体落实为：

1. 项目代码、配置、测试和文档均位于 `/home/zzl/armcanvas`；
2. 不设置指向 `/home/zzl/lerobot` 的 `PYTHONPATH`、软链接、editable install 或 Git submodule；
3. ArmCanvas 使用自己的 `.venv`，上游 LeRobot 从 PyPI、官方 release tag 或锁定 commit 安装；
4. 启动时检查 `lerobot.__file__` 的解析路径，如果落入 `/home/zzl/lerobot`，立即拒绝启动并给出修复方法；
5. 运行数据默认写入 `~/.local/share/armcanvas`，缓存写入 `~/.cache/armcanvas`，配置写入 `~/.config/armcanvas`；
6. 启动 LeRobot 子进程时显式设置隔离后的 `HF_HOME`、缓存目录、输出目录和工作目录；
7. CI 在干净容器中从零安装，不挂载本机现有 LeRobot 仓库；
8. 增加独立性测试：扫描仓库和生成配置，禁止出现 `/home/zzl/lerobot` 绝对引用；
9. 不重新发布 LeRobot 源码，只声明受支持的上游版本并保留其许可证和引用信息。

当前官方 LeRobot 主分支已经要求 Python 3.12，而 Seeed 教程仍包含 Python 3.10 环境说明。ArmCanvas 默认跟随官方稳定版，并通过兼容矩阵处理教程与上游的版本差异，不把教程中的旧环境命令硬编码为唯一方案。

## 6. 范围拆解

### 6.1 v1.0 必须覆盖

| 教程能力 | ArmCanvas 交互 | 验收结果 |
| --- | --- | --- |
| BOM、组装与供电提示 | 可勾选的准备清单，明确 SO-101 Pro 的 Leader 5V / Follower 12V 警告 | 用户完成安全确认后才能进入通电步骤 |
| 环境安装 | 环境体检页和平台化安装指引 | 显示通过/警告/失败及可复制的修复命令 |
| 串口发现 | 自动扫描 + 拔插识别向导 + 设备别名 | Leader/Follower 绑定可保存并重新验证 |
| 舵机初始化 | 单舵机连接向导、ID 分配、中位校准、连通性检查 | 能检测缺失/重复 ID 并保存报告 |
| 整臂校准 | 分步动作提示、进度、重新校准、校准文件管理 | Leader/Follower 均产生可追踪校准记录 |
| 遥操作 | 启动/停止、连接状态、关节遥测、相机画面 | 断连能报告原因并释放独占设备锁 |
| OpenCV 相机 | 扫描、拍照预览、分辨率/FPS/FourCC 配置 | 配置可绑定稳定名称并用于录制 |
| RealSense/Orbbec | 按序列号发现、彩色/深度流预览、依赖和 USBFS 诊断 | 支持教程中的相机组合或明确显示不兼容原因 |
| 数据采集 | 任务描述、episode 数、录制/重置时长、本地/Hub、进度控制 | 支持提前结束、丢弃重录、停止收尾和中断恢复 |
| 数据集可视化 | 数据集列表、元信息、视频/状态同步查看、episode 导航 | 本地及 Hub 数据集均可查看 |
| 数据回放 | 数据集/episode 选择、安全检查、真机回放 | 回放前确认设备、校准和相机/动作 schema |
| 训练 | 表单化策略配置、设备/显卡检查、实时日志、检查点 | ACT 能完整训练；其他策略由策略目录逐步启用 |
| 高级训练 | SmolVLA、Pi0、Pi0.5、GR00T、PEFT/LoRA、多 GPU 配置 | UI 仅展示当前环境真正支持的参数和依赖 |
| 模型推理 | 模型选择、任务、执行次数、安全停止和可选结果备注 | 模型根据视觉与关节状态驱动 Follower，并保存可复盘的推理记录 |
| Hub/W&B | 登录状态、上传开关、repo 选择、W&B 开关 | Token 不进入数据库和日志，失败可重试 |
| FAQ 故障 | 错误分类、诊断包、针对性修复建议 | 覆盖端口权限、缺失舵机、异常角度、相机超时、schema 不匹配等高频问题 |

### 6.2 首个可用版本 v0.1

为了尽快形成可验证的纵向闭环，v0.1 只承诺：

- Ubuntu x86_64；
- SO-ARM101 Leader + Follower；
- 普通 OpenCV USB 相机；
- 本地数据集；
- ACT 单 GPU 训练；
- 本地模型真机推理；
- Mock Robot 模式，使没有机械臂的贡献者也能开发前端和任务系统。

### 6.3 后续版本

- v0.2：SO-ARM100、Hub 上传、数据集浏览/质检、回放、RealSense；
- v0.3：Orbbec、Jetson 验证、远程训练节点、更多策略和多 GPU；
- v1.0：教程能力全部达到验收标准，完成安装器、兼容矩阵、双语文档和稳定迁移机制。

### 6.4 明确不做

- 不实现 3D 切片器或替代打印机软件，只提供清单、参数和权威资料链接；
- 不自行重写 Feetech、RealSense、Orbbec 或 CUDA 底层驱动；
- 不自行重写 ACT、Pi0、SmolVLA 等算法；
- 不在浏览器中接收或保存 sudo 密码；
- 不允许用户通过 API 提交任意 shell 命令；
- v1.0 前不提供公网多租户 SaaS；
- 不承诺浏览器中的红色停止按钮可以替代物理急停或断电装置。

## 7. 产品流程

### 7.1 新手主路径

```mermaid
flowchart LR
    A[欢迎与平台选择] --> B[环境体检]
    B --> C[硬件与电压确认]
    C --> D[端口/舵机配置]
    D --> E[Leader/Follower 校准]
    E --> F[相机配置]
    F --> G[遥操作验证]
    G --> H[数据采集]
    H --> I[数据质检]
    I --> J[训练]
    J --> K[模型推理]
```

每一步都有四类信息：

- 当前为什么要做；
- 系统自动检测到了什么；
- 用户现在需要做什么；
- 通过条件、失败原因和恢复入口。

### 7.2 主导航

| 页面 | 主要内容 |
| --- | --- |
| 总览 | 环境、设备、最近任务、数据集、训练运行和阻塞问题 |
| 初始设置 | 环境体检、硬件配置、串口、舵机、校准和相机向导 |
| 操作 | 遥操作、实时相机、关节遥测、停止控制 |
| 采集 | Leader/Follower 遥操作采集、空格开始/结束、episode 状态、丢弃重录、结束收尾 |
| 数据 | 数据集、episode 播放、状态曲线、质量标签、派生数据集、Hub 状态 |
| 训练 | 策略模板、资源估算、训练参数、日志、指标、检查点和产物 |
| 推理 | 模型部署、真机任务执行、安全停止、结果与视频 |
| 专用会话 | 初始化、遥操作、采集、训练、回放和推理各自显示进度、停止与恢复入口 |
| 设置 | 存储、Hub/W&B、网络访问、兼容版本、诊断包 |

## 8. 技术架构

### 8.1 总体架构

```mermaid
flowchart TB
    WEB[React Web App] -->|REST: 查询/命令| API[FastAPI API]
    WEB -->|WebSocket: 日志/进度/遥测| API
    API --> APP[应用服务层]
    APP --> JOB[持久化任务引擎]
    APP --> DB[(SQLite)]
    APP --> STORE[(Workspace / Datasets / Models)]
    JOB --> ADAPTER[LeRobot Compatibility Adapter]
    ADAPTER --> SDK[LeRobot Python API]
    ADAPTER --> CLI[受控 CLI 子进程]
    SDK --> HW[Serial / Cameras / GPU]
    CLI --> HW
    APP --> HUB[Hugging Face Hub / W&B]
```

### 8.2 建议技术栈

| 层 | 选择 | 理由 |
| --- | --- | --- |
| 前端 | React + TypeScript + Vite | 成熟、适合本地 Web UI，可与后端完全独立开发和构建 |
| 前端数据 | TanStack Query + 轻量本地状态 | 服务端状态、任务轮询/重连和表单状态边界清晰 |
| 前端测试 | Vitest + Testing Library + Playwright | 覆盖组件、API 合约和完整向导流程 |
| 后端 | Python 3.12 + FastAPI + Pydantic | 与当前官方 LeRobot Python 生态一致，自动生成 OpenAPI |
| 数据库 | SQLite + SQLAlchemy/Alembic | 单机部署足够，事务和迁移机制成熟，不额外要求数据库服务 |
| 长任务 | 自研轻量持久化 job runner + 独立进程组 | 首发无需 Redis/Celery，同时能管理 USB/GPU 独占和子进程生命周期 |
| 实时通信 | WebSocket/SSE；相机首发 MJPEG | 日志、状态、遥测与低门槛相机预览分开处理；后续可加 WebRTC |
| 依赖管理 | 独立虚拟环境 + 锁文件 | 杜绝借用现有 `/home/zzl/lerobot` 环境，保证可复现 |
| API 合约 | OpenAPI 生成 TypeScript client | 前后端不共享运行时代码，通过显式版本化协议协作 |

### 8.3 为什么使用“Python API + 受控 CLI”的混合适配器

- 设备发现、状态读取和可控的交互步骤优先使用 Python API，避免靠解析人类可读日志判断状态；
- 训练、录制等上游稳定 CLI 能力可以先通过参数数组启动，降低初期集成成本；
- 所有 CLI 参数必须由后端结构化配置生成，禁止拼接任意 shell 字符串；
- 每个适配器声明支持的 LeRobot 版本和 capabilities；
- 每次运行保存 `resolved-config.json`、依赖版本、参数数组和产物 manifest；
- 如果上游 API 或 CLI 改动，只修改适配器和兼容测试，不让变化扩散到前端。

### 8.4 后台任务状态机

统一状态：

`queued -> preparing -> waiting_for_user -> running -> finalizing -> succeeded | failed | cancelled | interrupted`

要求：

- 任务状态和关键事件写入 SQLite；
- 原始日志写文件，数据库只保存索引和摘要；
- 前端断线后按事件序号补拉，不能丢失最终状态；
- 后端重启后把遗留的运行态任务标记为 `interrupted`，按任务类型提供恢复或清理；
- 取消任务时终止整个子进程组，并执行设备释放/扭矩关闭的 best-effort 清理；
- 同一串口、相机或 GPU 任务使用资源锁，阻止互相抢占。

## 9. 后端模块

```text
backend/
  src/armcanvas/
    api/                 # REST、WebSocket、错误协议
    application/         # 用例编排
    domain/              # 设备、配方、任务、数据集、训练等领域模型
    adapters/
      lerobot/           # 上游版本兼容层
      devices/           # serial、udev、camera、GPU 探测
      hub/               # Hugging Face/W&B
    jobs/                # 持久化任务与进程监督
    persistence/         # SQLite、迁移、文件 manifest
    diagnostics/         # 规则、错误分类、诊断包
    security/            # 网络、token、日志脱敏
```

核心服务：

1. `SystemProbeService`：OS、架构、Python、GPU、CUDA、Torch、FFmpeg、磁盘和网络检查；
2. `DeviceDiscoveryService`：串口、USB、摄像头及稳定标识；
3. `HardwareProfileService`：机械臂型号、角色、电压、端口、ID 和校准引用；
4. `CalibrationService`：舵机初始化、整臂校准、重新校准和结果快照；
5. `TeleoperationService`：连接、遥操作会话、遥测和生命周期；
6. `CaptureService`：采集配方、episode 控制、恢复、收尾和上传；
7. `DatasetService`：索引、校验、查看、质量标签、派生和回放；
8. `TrainingService`：策略目录、参数验证、资源检查、日志、指标和检查点；
9. `InferenceService`：策略加载、真机推理、安全停止和执行记录；
10. `DiagnosticService`：从异常、日志和系统状态生成结构化诊断。

## 10. API 草案

所有接口放在 `/api/v1` 下，错误返回稳定的 `code`、`message`、`details`、`suggested_actions` 和 `trace_id`。

| 分类 | 关键接口 |
| --- | --- |
| 系统 | `GET /system/info`、`POST /system/checks`、`GET /compatibility` |
| 设备 | `GET /devices/serial`、`POST /devices/identify-port`、`GET /devices/cameras` |
| 配置 | `GET/POST /hardware-profiles`、`POST /hardware-profiles/{id}/verify` |
| 校准 | `POST /calibrations`、`POST /calibrations/{id}/actions`、`GET /calibrations/{id}` |
| 遥操作 | `POST /teleop-sessions`、`DELETE /teleop-sessions/{id}` |
| 采集 | `GET/POST /capture-recipes`、`POST /capture-runs`、`POST /capture-runs/{id}/actions` |
| 数据 | `GET /datasets`、`GET /datasets/{id}/episodes`、`POST /datasets/{id}/derive` |
| 回放 | `POST /replay-runs`、`DELETE /replay-runs/{id}` |
| 训练 | `GET /policies`、`POST /training-runs`、`POST /training-runs/{id}/cancel` |
| 推理 | `POST /inference/jobs`、`GET /inferences/{id}` |
| 任务 | `GET /jobs`、`GET /jobs/{id}`、`GET /jobs/{id}/events`、`WS /jobs/{id}/stream` |
| 视频/遥测 | `GET /streams/cameras/{id}`、`WS /telemetry/{session_id}` |

前端不能直接知道或调用 `lerobot-*` 命令；它只依赖 ArmCanvas API。

## 11. 数据模型

关键实体：

- `HardwareProfile`：型号、角色、版本、供电类型、端口绑定；
- `CameraProfile`：稳定标识、camera key、后端、流配置、用途；
- `CalibrationArtifact`：robot/teleop ID、上游版本、硬件指纹、校准数据路径和校验和；
- `CaptureRecipe`：任务文本、相机集合、episode 数、录制/重置时间、存储和上传策略；
- `DatasetRecord`：repo_id、本地路径、schema、相机键、episode 状态、Hub 同步状态；
- `EpisodeReview`：保留/丢弃/待定、标签、备注和审阅人；
- `TrainingRecipe`：策略、数据集、超参数、设备、精度、Hub/W&B 选项；
- `ModelArtifact`：检查点、本地/Hub 路径、训练运行、数据 schema 和指标；
- `InferenceRun`：模型、硬件、任务、执行结果、人工备注和输出数据集；
- `Job` / `JobEvent`：统一任务状态、进度、结构化事件和日志引用。

必须校验的跨流程不变量：

- 遥操作、采集、回放和推理使用相同硬件时，robot/teleop ID 必须与校准记录对应；
- 训练和推理的 camera key、状态/动作 schema 必须与数据集一致；
- 串口重新枚举后必须重新验证绑定，不能静默使用旧 `/dev/ttyACM*`；
- 校准记录的硬件指纹变化时必须提示重新校准；
- 删除原始数据集、模型和校准数据都必须二次确认，并优先进入可恢复回收区。

## 12. 安全设计

机械臂会真实运动，安全不是普通 UI 提示，而是系统约束。

### 12.1 运行前互锁

- 固定按 SO-ARM101 Pro 显示 Leader 5V / Follower 12V 供电确认；
- 校准、遥操作、回放、推理前检查设备类型、端口、校准和资源占用；
- 真机动作前要求用户确认工作区无人、线缆无缠绕、机械臂可自由运动；
- 回放和推理默认从保守模式开始，并明确提示物理急停/断电方式；
- 页面顶部在运动会话期间始终显示醒目的停止入口。

### 12.2 进程与设备安全

- 每个运动任务拥有独占设备锁；
- API 不允许绕过状态机直接发送任意电机命令；
- 子进程放入独立进程组，取消时依次发送正常停止、超时终止和强制终止；
- 捕获 `SIGINT`、`SIGTERM` 和后端异常，执行 best-effort disconnect/torque-disable；
- 串口拔出、相机连续超时、遥测心跳丢失时进入失败或安全停止状态；
- 软件停止不宣传为安全等级急停，文档要求配备可触及的物理断电手段。

### 12.3 应用安全

- 默认只监听 `127.0.0.1`；
- 开启局域网访问时强制设置访问 token，并显示风险提示；
- Hugging Face/W&B token 使用系统凭据或其官方登录机制，不写入 SQLite、任务参数或日志；
- 日志导出前脱敏用户目录、token、远程仓库私有信息；
- 所有外部命令使用固定可执行文件和参数数组，绝不经过 `shell=True`；
- 需要 udev/USBFS 等系统权限时，只生成可审阅命令或规则文件，由用户在终端确认执行。

## 13. 实施阶段与验收门

以下工期是单人全职且硬件可用时的粗略估算，技术验证后再修订。完整 v1.0 预计 10～14 周；4～6 周应形成可用纵向闭环。

### Phase 0：技术验证与决策记录（3～5 天）

工作：

- 在 ArmCanvas 独立环境安装当前官方稳定版 LeRobot；
- 验证 Python 3.12、SO101、OpenCV、录制、训练和停止清理的 API/CLI 边界；
- 记录 Seeed 教程版本与官方稳定版的命令/配置差异；
- 评估 LeLab 已有能力，确认 ArmCanvas 的差异化功能不退化成重复实现；
- 建立兼容适配器接口和 3～5 篇 ADR。

验收门：

- 在没有 `/home/zzl/lerobot` 参与的环境中完成一次 Mock 流程；
- 确认目标 LeRobot 精确版本、Python/Torch 组合和最小硬件矩阵；
- 明确哪些流程使用 Python API、哪些暂用 CLI 子进程。

### Phase 1：工程骨架与任务系统（1～2 周）

工作：

- 建立前端、后端、OpenAPI client、SQLite 迁移、配置目录；
- 完成任务状态机、日志流、取消、重连、资源锁；
- 完成系统体检页、总览页和 Mock Robot；
- 建立 CI、lint、unit test、API contract test 和 Playwright 冒烟测试。

验收门：

- 前后端可独立启动；
- Mock 长任务在刷新页面后继续运行并可重新订阅；
- 后端异常重启后任务状态正确收敛为 `interrupted`。

### Phase 2：硬件设置、校准和遥操作（2 周）

工作：

- 串口发现、拔插识别、权限诊断；
- 硬件 Profile、供电确认、舵机初始化和整臂校准向导；
- OpenCV 相机扫描、预览和配置；
- Leader/Follower 遥操作、遥测、停止与错误恢复。

验收门：

- 新用户可不拼命令完成 SO101 双臂校准和遥操作；
- 错端口、缺失舵机、权限不足、重复占用均返回可理解的诊断；
- 停止/崩溃测试后串口可重新连接，不遗留失控子进程。

### Phase 3：数据采集闭环（2 周）

工作：

- Capture Recipe、等待开始、倒计时、episode 状态机和相机预览；
- 空格开始/结束、丢弃重录、正常停止、finalize、resume；
- 本地数据索引、manifest、磁盘空间预估；
- Hugging Face 登录检测和可选上传。

验收门：

- 完成 5 个 episode 的采集并生成可读取 LeRobotDataset；
- 模拟中断后可恢复追加，数量语义无歧义；
- 失败 episode 不会静默混入“已通过”数据。

### Phase 4：数据质检、可视化和回放（1～2 周）

工作：

- 数据集和 episode 浏览；
- 视频、状态、动作时间轴同步展示；
- 保留/丢弃/待定标签，按选择创建派生数据集；
- schema 预检和真机回放安全向导。

验收门：

- 用户能定位、标记和排除失败 episode；
- 派生数据集保留来源、变换和校验信息；
- schema 或校准不匹配时阻止回放。

### Phase 5：训练、模型与推理（2～3 周）

工作：

- 策略目录和配置 schema；
- 先实现 ACT 单 GPU，再按兼容性启用 Diffusion/SmolVLA/Pi0/Pi0.5/GR00T；
- 实时日志、训练指标、检查点、取消和恢复能力；
- W&B 可选集成、Hub 模型上传；
- 真机推理和执行数据记录；
- PEFT/LoRA 与多 GPU 作为高级配置，隐藏不适用于当前环境的选项。

验收门：

- 从 ArmCanvas 采集的数据可启动 ACT 训练、产生检查点并完成真机推理；
- 运行记录能完整复现数据集、策略、版本、参数和产物；
- 显存不足、依赖缺失、camera key 不一致等问题在运行前或失败时给出明确诊断。

### Phase 6：相机、Jetson 与开源发布加固（1～2 周）

工作：

- RealSense/Orbbec 与 USB 带宽/USBFS 诊断；
- Jetson 兼容性验证和平台说明；
- 双语 README、安装器、示例、贡献指南、安全政策；
- 发布包、升级/迁移、诊断包、硬件在环测试清单。

验收门：

- 新机器按照 README 可从空环境完成安装；
- `v1.0` 教程功能矩阵全部有测试证据或硬件验收记录；
- GitHub Release 包含变更、兼容矩阵、已知问题和迁移说明。

## 14. 测试策略

### 14.1 自动测试

- 领域单元测试：状态机、不变量、配置解析、错误映射；
- 适配器契约测试：使用假 LeRobot SDK/CLI 固定输入输出；
- API 测试：鉴权、资源锁、并发、取消、重启恢复；
- 前端组件测试：向导、危险确认、表单约束、错误恢复；
- Playwright：环境体检 -> 校准 -> 采集 -> 数据查看 -> 训练 -> 推理；
- 独立性测试：禁止本地仓库路径、干净容器安装；
- 兼容矩阵 CI：至少对当前支持的两个 LeRobot patch 版本运行适配器测试。

### 14.2 硬件在环测试

自动 CI 无法证明真机安全，需要维护版本化 HIL 清单：

- SO101 Pro 的供电与校准；
- 串口顺序交换、拔出、重新插入和权限不足；
- 舵机缺失/错误 ID/异常中位值；
- 单/双 OpenCV 相机和 USB2/USB3 场景；
- 录制中断、磁盘不足、上传失败；
- 遥操作、回放、推理期间的取消、后端崩溃和断线；
- 训练 OOM、用户取消、检查点恢复；
- camera key 和硬件校准不匹配。

每个正式版本保存 HIL 结果、硬件清单、上游版本和操作者签名。

## 15. 开源仓库规划

建议目录：

```text
armcanvas/
  frontend/             # 独立 React 应用
  backend/              # 独立 FastAPI 应用与 LeRobot adapters
  docs/                 # 用户、开发、架构、兼容、安全文档
  tests/
    e2e/
    hil/                # 硬件在环清单与报告模板
  deploy/               # 本地服务、可选容器与系统服务模板
  scripts/              # 安装、体检、发布辅助脚本
  PROJECT_PLAN.md
  README.md
  README.zh-CN.md
  LICENSE
  CONTRIBUTING.md
  CODE_OF_CONDUCT.md
  SECURITY.md
```

开源默认建议：

- Apache-2.0 许可证，与 LeRobot 生态兼容；
- README 显著声明 ArmCanvas 是社区项目，与 Hugging Face/Seeed Studio 无官方隶属关系；
- 不直接复制 Seeed 教程图片或文字，除非确认许可证允许；优先链接权威来源并写原创向导；
- GitHub Actions 执行 lint、类型检查、单元测试、E2E Mock 测试、前后端构建和依赖审计；
- 使用 Conventional Commits、自动 changelog 和语义化版本；
- Issue 模板至少包含 Bug、Hardware compatibility、Feature、Safety incident；
- PR 必须说明是否影响真实运动、数据格式或上游兼容性。

## 16. 主要风险与应对

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| 与官方 LeLab 功能重叠 | 社区采用动力不足 | 坚持诊断、教程向导、持久化实验、数据质检和远程分离部署的差异化；每个里程碑复查 |
| LeRobot 更新快 | CLI/API 频繁失配 | 版本适配器、capability manifest、精确锁定、兼容测试和清晰升级窗口 |
| Seeed 教程与官方版版本不同 | 用户照教程和 UI 得到不同结果 | 将“流程语义”与具体参数分离，显示当前环境对应的命令预览和版本说明 |
| USB/串口设备名不稳定 | 误连 Leader/Follower | 拔插识别、USB 属性指纹、udev 建议和运行前重验 |
| 相机带宽与驱动复杂 | 丢帧、卡顿、录制失败 | 预览压测、USB 拓扑/带宽提示、保守默认值、平台兼容矩阵 |
| 浏览器停止不等于物理急停 | 人身/设备风险 | 明确边界、物理断电要求、进程清理、设备心跳和保守启用 |
| 训练资源差异大 | OOM、耗时不可预测 | 训练前估算、设备探测、策略预设、低资源模式和可恢复检查点 |
| Token/隐私泄漏 | 私有数据暴露 | 官方凭据机制、日志脱敏、本地绑定、局域网鉴权和上传显式确认 |
| 单人范围过大 | 长期没有可用版本 | 按纵向闭环交付，v0.1 只做 SO101 + OpenCV + 本地数据 + ACT |

## 17. 需要确认的产品决策

本计划先采用以下默认答案，确认后再进入编码：

1. **上游选择**：默认使用 Hugging Face 官方稳定版 LeRobot，不依赖 Seeed 的本地 fork；
2. **首发平台**：Ubuntu x86_64 优先，Jetson 在基础闭环稳定后验证；
3. **首发硬件**：SO-ARM101 优先，SO-ARM100 随后加入兼容测试；
4. **首发相机**：OpenCV USB 相机优先，RealSense/Orbbec 放到后续里程碑；
5. **首发训练**：ACT 单 GPU 优先，高级 VLA 和多 GPU 使用策略插件逐步加入；
6. **部署方式**：USB/GPU 主机原生后端 + 独立 Web 前端，默认仅本机访问；
7. **许可证**：Apache-2.0；
8. **项目名**：ArmCanvas，正式发布前做最后一次品牌与包名核验。

## 18. Phase 0 执行清单

用户确认计划后，Phase 0 已按以下范围完成，没有提前铺开正式页面：

1. [x] 创建最小 monorepo、许可证和双语 README 骨架；
2. [x] 建立独立 Python 3.12 环境并锁定官方 LeRobot v0.6.0；
3. [x] 实现启动路径保护，证明不会解析到 `/home/zzl/lerobot`；
4. [x] 完成 LeRobot capability probe 和 Mock adapter；
5. [x] 验证串口/相机探测与任务取消的最小样例；
6. [x] 根据验证结果更新兼容矩阵、教程差异、ADR 和验收报告。

详细证据见 [Phase 0 验收报告](docs/reports/PHASE_0_ACCEPTANCE.md)。这些技术验证结果已作为
Phase 1 的适配器、诊断和任务系统输入。

## 19. Phase 1 执行清单

1. [x] 建立 FastAPI 与 React/TypeScript 前后端，支持分别启动；
2. [x] 建立 SQLite/Alembic 模式、任务状态机、JSONL 日志和资源锁；
3. [x] 实现 WebSocket 实时更新、事件序号补拉、取消和后端重启收敛；
4. [x] 完成纯中文总览、环境体检和 Mock Robot 页面；后续将通用任务中心替换为各流程专用会话页；
5. [x] 从 OpenAPI 生成 TypeScript 类型，并检查合约是否过期；
6. [x] 建立 GitHub Actions、lint、unit/API contract test 和 Playwright Chromium 冒烟测试；
7. [x] 验证页面刷新重连和后端重启 `interrupted` 语义。

详细证据见 [Phase 1 验收报告](docs/reports/PHASE_1_ACCEPTANCE.md)。下一次实现从
Phase 2 开始，目标是在明确供电和安全确认后，完成 SO-101 的串口绑定、校准、OpenCV
相机和遥操作。

## 20. Phase 2 执行清单

1. [x] 实现 SO-101 Pro Hardware Profile、Leader 5V / Follower 12V 供电约束与四项安全确认；
2. [x] 实现串口只读发现、拔插识别、USB 序列号重映射、双端口绑定和 `dialout` 诊断；
3. [x] 实现双重真机安全门、串口资源锁和独立进程组执行器；
4. [x] 实现 Leader/Follower 舵机 ID 初始化交互向导；
5. [x] 实现 Leader/Follower 五个限位轴的环形双端点采集、中心值自动计算、第 5 轴固定全量程、可选微调、枚举 stdin 和刷新恢复；
6. [x] 实现 OpenCV 视频节点、配置保存、显式取帧和 MJPEG 预览；
7. [x] 实现 30Hz 遥操作、5° 目标限幅、六关节遥测、停止和 best-effort 卸载扭矩；
8. [x] 实现纯中文硬件设置、校准、相机、遥操作页面与任务交互面板；
9. [x] 编写后端、前端和 Playwright 测试代码及 Phase 2 架构/安全文档；
10. [ ] 按项目所有者安排，后续统一执行自动测试和真机验收。

待验收项见 [Phase 2 待验收清单](docs/reports/PHASE_2_PENDING_ACCEPTANCE.md)。按照当前开发约定，
先连续完成后续阶段的代码实现，最后再由项目负责人统一启动测试与验收；“已实现”不等同于“已验收”。

## 21. Phase 3 执行清单

1. [x] 实现可复用 Capture Recipe、单任务描述、episode 数量/时长/复位时间与相机选择；
2. [x] 实现新建与 resume 两种明确写入语义，恢复采集按“本次新增数量”计数；
3. [x] 实现等待空格开始、三秒倒计时、录制、保存、复位、finalize 和可选上传状态机；
4. [x] 实现空格结束并保存、丢弃并重录、正常停止并 finalize 三种浏览器控制；
5. [x] 实现异常/取消时丢弃未保存 episode、父进程退出保护和相机/串口/数据集资源锁；
6. [x] 复用 LeRobot v0.6.0 `record_loop`、`LeRobotDataset.create/resume` 和 schema 兼容检查；
7. [x] 实现 ArmCanvas 本地 manifest、数据集索引、占用大小和保守磁盘空间预估；
8. [x] 实现 Hugging Face 本地登录检测，上传保持默认关闭且不读取、记录或传递 token；
9. [x] 实现纯中文采集配方、采集会话和本地数据集页面，并提供录前相机预览；
10. [x] 编写 Phase 3 后端、前端与浏览器测试代码及架构/安全文档；
11. [ ] 按项目所有者安排，后续统一执行自动测试、数据可读性检查和真机验收。

待验收项见 [Phase 3 待验收清单](docs/reports/PHASE_3_PENDING_ACCEPTANCE.md)。接下来继续实现
Phase 4 数据质检、可视化与回放，所有测试和真实硬件操作仍保持延后。

## 22. Phase 4 执行清单

1. [x] 实现本地数据集与 episode 元数据浏览，并保存独立于原数据的三态质检标签和备注；
2. [x] 实现合并视频时间偏移、episode 本地播放位置与状态/动作时间轴同步；
3. [x] 实现 Parquet 按需读取、最大点数降采样和六关节曲线切换；
4. [x] 实现按 keep/pending 规则创建不可变派生副本，保存来源、筛选和源 episode 映射；
5. [x] 实现数据集双资源锁、派生中断/失败状态和来源数据保护；
6. [x] 实现 LeRobot v3、机器人类型和六关节 action schema 预检；
7. [x] 实现硬件 Profile、校准记录和起始姿态三层回放安全门；
8. [x] 实现 Follower 5° 限幅、浏览器二次确认、停止与 best-effort 扭矩关闭；
9. [x] 实现纯中文数据质检、派生与回放会话页面；
10. [x] 编写 Phase 4 后端与 Playwright 测试代码、架构和安全验收文档；
11. [ ] 按项目所有者安排，后续统一执行自动测试、真实数据与真机回放验收。

待验收项见 [Phase 4 待验收清单](docs/reports/PHASE_4_PENDING_ACCEPTANCE.md)。接下来继续实现
Phase 5 训练、模型与推理；测试、GPU 训练和真实硬件操作继续延后。

## 23. Phase 5 执行清单

1. [x] 实现 ACT、Diffusion、SmolVLA、Pi0、Pi0.5、GR00T 动态策略目录与依赖阻塞原因；
2. [x] 实现数据质检/schema、CUDA/显存建议、磁盘和集成登录训练前检查；
3. [x] 实现持久化 Training Recipe、保守默认值和按策略隐藏高级参数；
4. [x] 实现受监督 LeRobot 训练进程、GPU/数据集/模型资源锁和结构化指标；
5. [x] 实现 resolved config、检查点发现、模型 manifest、取消与检查点恢复；
6. [x] 实现 W&B 和 Hub 可选集成，token 不进入 API、数据库、参数和日志；
7. [x] 实现模型/数据/Profile/相机/校准预检与模型推理最终确认；
8. [x] 实现官方 episodic rollout、5° 限幅、独立推理记录和安全停止；
9. [x] 实现可选完成/未完成、中文备注和推理数据复盘入口；
10. [x] 实现纯中文训练向导、训练会话、模型资产、推理向导与推理会话页面；
11. [x] 编写 Phase 5 后端与 Playwright 测试代码、架构和待验收文档；
12. [ ] 按项目所有者安排，后续统一执行自动测试、GPU 训练和真机推理验收。

待验收项见 [Phase 5 待验收清单](docs/reports/PHASE_5_PENDING_ACCEPTANCE.md)。接下来继续实现
Phase 6 相机、平台诊断与开源发布加固，仍不提前执行测试或硬件验收。

## 24. Phase 6 执行清单

1. [x] 将相机配置扩展为 OpenCV、RealSense、Orbbec 三种显式后端和稳定设备标识；
2. [x] 实现 RealSense SDK 发现、彩色/可选深度取帧、MJPEG 与 LeRobot 采集/推理分派；
3. [x] 实现 Orbbec RGB/UVC 接入，并在 API、预检和 worker 明确阻止不受支持的深度采集；
4. [x] 实现 USB 拓扑、USBFS、已配置相机理论带宽和多设备风险提示；
5. [x] 实现 Linux/Jetson/Tegra 平台识别与“不夸大未验收能力”的支持级别；
6. [x] 实现设置与诊断页面、外部集成状态和脱敏诊断 ZIP 下载；
7. [x] 实现独立安装、生产启动、备份升级、源码发布包与 SHA-256 脚本；
8. [x] 补齐中英文 README、示例、贡献指南、行为准则、安全政策和故障排查；
9. [x] 补齐 Issue/PR 模板、tag Release workflow、变更记录、兼容矩阵与已知问题；
10. [x] 编写 Phase 6 后端与 Playwright 测试代码、Jetson/相机指南和 HIL/发布清单；
11. [ ] 按项目所有者安排，后续统一执行 Phase 2～Phase 6 软件、数据、GPU 和真机验收。

待验收项见 [Phase 6 待验收清单](docs/reports/PHASE_6_PENDING_ACCEPTANCE.md)。计划内功能实现完成后，下一步是统一生成合约、进行静态审阅，然后由项目负责人决定何时启动验收。

## 25. 规划依据

- [Seeed Studio：基于 LeRobot 的 SO-ARM100/SO-ARM101 入门教程](https://wiki.seeedstudio.com/cn/lerobot_so100m_new/)
- [Hugging Face LeRobot 官方仓库](https://github.com/huggingface/lerobot)
- [Hugging Face LeRobot 官方文档](https://huggingface.co/docs/lerobot)
- [Hugging Face LeLab 官方 Web UI](https://github.com/huggingface/leLab)
- [TheRobotStudio SO-ARM100 项目](https://github.com/TheRobotStudio/SO-ARM100)

---

本文件同时作为项目路线图。Phase 0 和 Phase 1 已完成验收，Phase 2～Phase 6 已实现、待统一验收；
所有自动化测试、真实硬件测试和阶段验收统一留到实现完成后执行。

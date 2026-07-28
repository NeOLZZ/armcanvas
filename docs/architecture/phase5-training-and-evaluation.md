# Phase 5 训练、模型与推理架构

```text
经过质检的数据集
  │ schema / 标签 / GPU / 磁盘预检
  ▼
Training Recipe（SQLite）
  │ 结构化白名单参数
  ▼
training.worker ── lerobot_train（独立进程组）
  ├─ resolved-config.json
  ├─ JSONL 任务日志与 loss/step 指标
  └─ checkpoints/*/pretrained_model
          │
          ▼
armcanvas-model.json
  │ 模型、数据集、Profile、配方和检查点来源
  ▼
inference.worker ── lerobot_rollout episodic
  ├─ 浏览器最终运动确认
  ├─ Follower 5° 相对动作限幅
  ├─ 独立推理记录 LeRobotDataset
  └─ 可选的完成/未完成与人工备注
```

策略目录不会把“代码目录存在”等同于“当前可训练”。它逐项检查策略模块和额外依赖，并结合所选设备
检查 CUDA、显存建议与模型目录磁盘空间。ACT 是新手推荐基线；Diffusion 可从头训练；SmolVLA、
Pi0、Pi0.5 和 GR00T 必须显式提供兼容预训练模型，只有策略声明支持且安装了 PEFT 时才显示 LoRA。

训练进程只接收后端从 Pydantic 模型生成的参数数组，不接受任意 shell 字符串。数据集根目录、模型输出
和恢复检查点在 worker 中再次解析并确认位于 ArmCanvas 隔离目录。取消或后端重启会把任务、模型和
写入中的推理记录统一收敛为 interrupted；已有完整检查点可通过原训练配方恢复。

Hub 和 W&B 默认关闭。状态接口只判断各客户端的环境变量或本地凭据缓存是否存在，API、数据库、任务
参数、resolved config 和日志都不保存 token。启用上传时仍由官方客户端在子进程内读取本机凭据。

模型推理复用训练数据的 Hardware Profile 与相机顺序，在 API 阶段检查模型检查点、LeRobot v3 schema、
action 顺序和 Follower 校准。任务创建后先停在 `waiting_for_user`，只有浏览器发出枚举命令
`begin_inference` 才加载模型和连接硬件。推理进程通过 `lerobot_rollout` 持续读取相机和关节状态，
由模型生成动作并驱动 Follower；该软件门不能替代物理断电。

# Phase 3 数据采集运行架构

```text
中文采集配方页
  ├─ 录前预览（显式打开，开始采集前必须关闭）
  ├─ 磁盘估算 / Hub 本地登录状态
  └─ POST /capture/jobs + 本次安全确认
          │
          ▼
JobCoordinator（串口、相机、数据集资源锁）
          │ 独立进程组 + 父进程死亡信号
          ▼
capture.worker
  ├─ SO101 Leader/Follower + 5° Follower 目标限幅
  ├─ LeRobot v0.6.0 record_loop
  ├─ LeRobotDataset.create / resume / finalize
  ├─ 未录制时仍保持 Leader → Follower 遥操作
  ├─ stdin 枚举控制：begin / finish / discard / stop
  └─ stdout 结构化状态事件
          │
          ├─ LeRobotDataset v3 文件
          └─ armcanvas-manifest.json（原子替换）
```

数据集容器只能由后端在 `ARMCANVAS_DATA_HOME/datasets/<UUID>` 分配，LeRobot 根目录固定为其下的
`dataset/`，ArmCanvas manifest 与其并列。恢复采集必须同时满足
硬件配置、`repo_id` 和 LeRobot `meta/info.json` 检查；LeRobot 还会校验当前机器人、相机、FPS 与
原数据集 schema。工作进程连接完成后先进入 `waiting_to_record`，保持遥操作但不写帧；页面仅在输入控件未聚焦时把空格键映射为 `begin_episode` 或 `finish_episode`。开始命令之后保留三秒倒计时，结束命令只保存已经写入帧的当前 Episode。正式采集时，相机预览服务保留同一物理 video 节点，防止第二次打开。

Hub 上传默认关闭。状态接口只调用本地凭据发现，不把 token 放入数据库、任务参数、命令行或日志。

# Phase 4 数据质检、派生与回放架构

```text
ArmCanvas 数据集容器
  ├─ dataset/                     # 不修改的 LeRobotDataset v3 数据
  │   ├─ meta/info.json
  │   ├─ meta/episodes/*.parquet
  │   ├─ data/*.parquet
  │   └─ videos/*.mp4
  ├─ armcanvas-manifest.json      # 来源、任务、硬件、派生记录
  └─ armcanvas-reviews.json       # keep / discard / pending + 备注
```

浏览器只通过版本化 API 读取数据。视频接口只接受元数据中存在的 feature key，并在返回前确认解析后的
MP4 仍位于该数据集根目录。状态与动作曲线由后端从 Parquet 按最大点数降采样；前端用 episode 在合并
视频中的 `from_timestamp` 将视频时间映射到 episode 本地时间，统一驱动滑块和曲线游标。

质量标签不会删除或覆盖原数据。创建派生数据集时，后端先固定被保留和排除的源 episode 编号，再在
独立任务中调用锁定版 LeRobot 的 episode 删除/重编号能力。新 manifest 保存来源数据集、筛选标签、
保留列表与排除列表，并使用来源和目标两个数据集资源锁。

真机回放是分成两道门的受监督任务：API 先校验数据格式、六关节动作顺序、采集硬件 Profile 和校准
记录；子进程连接 Follower 后只读取当前姿态，在各普通关节差值不超过 10°、夹爪不超过 15°时进入
`waiting_for_user`。只有浏览器再次发送枚举动作 `begin_replay` 才开始逐帧回放。Follower 始终启用
5° 相对目标限幅并在结束时卸载扭矩。软件停止仍不能代替物理断电。

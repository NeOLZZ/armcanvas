# ADR 0008：浏览器控制采集工作进程，不模拟全局键盘

- 状态：已采纳，待真机验收
- 日期：2026-07-22

## 决策

ArmCanvas 使用自己的受监管 Python 工作进程调用 LeRobot v0.6.0 的 `record_loop`、
`LeRobotDataset.create/resume` 和兼容性检查。浏览器只能发送枚举动作：提前完成、丢弃重录、
正常停止。工作进程通过结构化 stdout 事件反馈倒计时、录制、保存、复位、finalize 和上传状态。

不向桌面注入方向键或 Escape，也不依赖前端窗口拥有系统键盘焦点。停止和异常时，当前未保存
episode 会调用 `clear_episode_buffer()`，已保存 episode 才进入 manifest 的计数。

## 原因

LeRobot 官方 CLI 的键盘监听适合本地终端，但浏览器无法可靠、安全地控制全局键盘。枚举协议能让
API 校验动作上下文、保留操作日志，并维持父进程退出、独立进程组和资源锁等既有安全边界。

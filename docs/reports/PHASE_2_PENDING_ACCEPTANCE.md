# Phase 2 待验收清单

- 日期：2026-07-22
- 状态：实现完成，未执行验收
- 原因：按项目所有者要求，先完成计划实现，后续统一测试验收

## 已实现范围

- SO-101 Pro Hardware Profile、Leader 5V / Follower 12V 电压约束、四项安全确认和双端口绑定；
- 串口只读枚举、拔插识别、USB 序列号重映射、`dialout` 诊断和真实动作 preflight；
- Leader/Follower 舵机 ID 初始化交互任务；
- Leader/Follower 双端点采集、中心值自动计算与低速验证交互任务；
- 交互 stdin 白名单、持久化提示、刷新恢复、资源锁和进程树取消；
- OpenCV 相机配置、`/dev/v4l/by-id` 稳定路径、显式取帧探测与 MJPEG 预览；
- 30Hz 遥操作 worker、5° 目标限幅、六关节遥测、停止清理和 Linux 父进程死亡保护；
- 纯中文硬件、校准、相机、遥操作页面和任务交互面板；
- OpenAPI/TypeScript 合约与对应后端、前端、Playwright 测试代码。

## 待统一执行

1. 运行后端 pytest/Ruff、前端 TypeScript/ESLint/Vitest/build 和 Playwright；
2. 确认未完成网页安全确认时所有真实硬件 API 均被拒绝；
3. 将用户加入 `dialout` 并重新登录；
4. 断电状态核对 SO-101 Pro Leader 5V / Follower 12V 以及正负极；
5. 使用两块控制板完成拔插识别、舵机 ID 初始化和双臂校准；
6. 对每个视频节点确认取帧、分辨率/FPS/FOURCC 和释放后可重新打开；
7. 从小幅度开始遥操作，检查关节方向、限幅、遥测、软件停止和物理断电；
8. 模拟页面刷新、网络断线、后端中断和串口拔出，确认任务终态与资源释放。

## 当前机器阻塞项

当前用户尚未加入 `dialout` 组，因此在完整注销并重新登录前，不应尝试任何真实串口任务。

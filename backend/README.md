# ArmCanvas Backend

ArmCanvas 的 Python 后端核心包。当前包含隔离保护、环境/平台/设备探针、持久化任务、
SO-101 硬件流程、OpenCV/RealSense/Orbbec RGB 相机、数据闭环、训练、模型、推理与脱敏诊断包。Phase 2–6 能力待统一验收。

面向用户的中文说明位于仓库根目录 `README.md`。

安装 Phase 0 的轻量开发依赖：

```bash
python -m pip install --constraint constraints-phase0.txt -e ".[dev]"
```

安装经过首发平台验收的 LeRobot 集成依赖：

```bash
python -m pip install --constraint constraints-phase0.txt -e ".[dev,lerobot]"
```

`constraints-phase0.txt` 固化 Ubuntu/NVIDIA 验收过的关键解析版本；LeRobot 依赖本身
进一步锁到官方 v0.6.0 对应 commit，避免传递依赖变化造成不可复现安装。

RealSense 另需 `.[realsense]`。Orbbec 在固定 LeRobot 版本中仅支持 RGB/UVC，后端会拒绝深度采集请求。

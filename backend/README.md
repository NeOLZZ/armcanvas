# ArmCanvas Backend

ArmCanvas 的 Python 后端核心包。Phase 0 仅包含隔离保护、环境/设备探针、兼容适配器、Mock 流程和可取消任务监督器。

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

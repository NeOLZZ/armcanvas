# NVIDIA Jetson 平台说明

Jetson 当前支持级别是“已有安装与诊断路径，等待真实硬件验收”，不是稳定承诺。平台诊断会读取设备型号和 Tegra 标识，不会假设 `nvidia-smi` 一定存在。

## 建议流程

1. 使用与设备匹配的 NVIDIA JetPack/L4T 系统镜像，并先确认 CUDA 可被系统 Python/PyTorch 使用；
2. 安装 aarch64 版本 Miniforge、Node.js 22、FFmpeg 和构建工具；
3. 运行 `./scripts/install.sh --env armcanvas`，不要复用系统或已有 LeRobot 环境；
4. 打开“环境体检”和“设置”，记录架构、Torch/CUDA、存储与 USB 诊断；这些页面不会执行机械臂动作；
5. 按 HIL 清单核对供电、串口和物理断电条件，再逐项执行真实硬件流程。

## 常见差异

- Jetson 的 PyTorch/CUDA wheel 通常必须与 JetPack/L4T 对应；安装器不会替你更换系统 CUDA；
- `nvidia-smi` 缺失不等于 GPU 不可用，可结合 `tegrastats` 或 `jtop` 观察显存、功耗和温度；
- aarch64 的 RealSense Python wheel/系统 SDK 可用性可能与 x86_64 不同；若依赖不可用，相机向导会保持阻塞；
- 共享内存架构下“可用系统内存”也影响训练，建议降低 batch size、worker 数和相机分辨率；
- USB 相机、串口控制板和外置硬盘可能共享控制器，必须检查 `lsusb -t`。

验收结果请记录 Jetson 型号、L4T、Python、Torch/CUDA、LeRobot、相机固件、功耗模式和是否发生降频，但不要公开设备序列号。

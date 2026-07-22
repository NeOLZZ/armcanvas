# Phase 6：相机、平台诊断与发布边界

## 相机后端

数据库显式保存 `backend`、稳定 `device_id` 和 `use_depth`。OpenCV/Orbbec RGB 使用 V4L2 路径；RealSense 使用 `realsense:<serial>` 资源键，避免被当作文件路径解析。取帧、MJPEG、采集和评估都按后端分派。

RealSense 复用 LeRobot v0.6 的 `intelrealsense` 配置。Orbbec 只提供 RGB/UVC；API schema、预检和 worker 均拒绝深度请求，保证能力声明与数据产物一致。

## 诊断

平台诊断只读访问 OS、内核、设备树与 Tegra 标识。USB 诊断读取 USBFS、`lsusb -t` 和已保存相机配置，带宽数值仅作保守风险提示，不用于自动修改系统。

诊断包只写入 ArmCanvas 输出目录，包含脱敏的 doctor、平台、USB、相机后端、产物索引、任务摘要与日志尾部。它排除 SQLite、数据集和模型，并对已知 Token/密码字段与文本形式二次遮盖。

## 发布

安装器创建专属 conda 环境并构建前端；升级器先备份数据库与 manifest，再快进源码并安装依赖；源码打包器排除 `.git`、依赖目录、测试产物和缓存，生成 SHA-256。GitHub tag workflow 仍需通过软件检查，真实硬件证据由版本化 HIL 记录提供。

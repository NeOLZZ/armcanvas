# RealSense 与 Orbbec 相机

## Intel RealSense

安装时使用 `./scripts/install.sh --with-realsense`。相机向导通过 `pyrealsense2` 按序列号发现设备，取帧成功后才允许保存。开启深度流会将 `use_depth` 写入采集快照，并由 LeRobot v0.6 的 `intelrealsense` 后端处理。

遇到超时先检查：

1. 相机是否直接连接 USB 3.x 端口；
2. “设置”页 USB 拓扑中是否与多个高带宽设备共用同一根控制器；
3. 彩色与深度分辨率/FPS 是否为设备支持的组合；
4. `usbfs_memory_mb` 是否低于页面建议值；
5. 是否有其他进程正在预览相机。

ArmCanvas 只提示 USBFS 风险，不会自动使用 sudo 修改内核参数。修改系统设置前应查阅发行版和相机 SDK 文档，并在重启后重新诊断。

## Orbbec

锁定的 LeRobot v0.6 没有原生 Orbbec 深度相机适配器。ArmCanvas 只把可枚举为 Linux V4L2 节点的 Orbbec 彩色流接入 OpenCV，保存为 `orbbec` 后端但明确标记 `RGB only`。请求 Orbbec 深度采集会在 API 和 worker 两层被拒绝。

未来加入深度支持时应实现独立适配器、时间戳同步、深度单位/对齐元数据、断线恢复和数据 schema 迁移，不能仅把 SDK 预览当作数据采集完成。

## 多相机建议

- 优先选择稳定的 `/dev/v4l/by-id` 路径或 RealSense 序列号；
- MJPG 通常比未压缩 YUYV 占用更少 USB 带宽，但画质和 CPU 解码成本不同；
- 同时使用多台深度相机前，在设置页核对理论带宽并查看 `lsusb -t`；
- 采集配方 FPS 不得高于任何绑定相机的 FPS。

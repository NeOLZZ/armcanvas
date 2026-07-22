# Phase 6 待验收清单

Phase 6 的多相机后端、平台/USB 诊断、脱敏诊断包、设置页、安装升级发布脚本和开源文档已完成编写。按项目负责人的安排，目前未运行自动测试、干净机安装、相机、Jetson 或发布验收，因此不能提前宣称通过。

## 软件验收

- 执行 Phase 0–6 后端、迁移、OpenAPI、前端、Playwright 和独立性检查；
- 从上一个数据库版本升级，确认相机字段默认值和降级路径；
- 用人工构造的 Token/密码/Authorization 日志检查诊断包脱敏和路径边界；
- 在全新 Ubuntu 主机运行安装、启动、升级、备份和源码包 SHA-256 校验；
- 验证中文 README 主路径和英文入口中的每条命令；
- 创建测试 tag，确认 Release 包含变更、兼容矩阵、已知问题和迁移说明。

## 相机与平台验收

- OpenCV、RealSense RGB、RealSense RGB+Depth 和 Orbbec RGB/UVC 分别完成发现、取帧、预览与采集；
- 证明 Orbbec 深度请求在 API 和 worker 层均被阻止；
- 多相机跨 USB 控制器持续采集，核对页面带宽提示、USBFS 和实际掉帧；
- 在目标 Jetson 型号完成干净安装、Mock、相机、采集和最小 ACT 训练；
- 将所有结果记录到 `tests/hil/CHECKLIST.md` 的副本或版本化报告。

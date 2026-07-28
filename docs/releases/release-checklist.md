# 发布清单

## 版本内容

- [ ] `CHANGELOG.md` 从 Unreleased 移入目标版本；
- [ ] 包版本、API 版本和 tag 一致；
- [ ] OpenAPI 与 TypeScript 类型已重新生成；
- [ ] 兼容矩阵、已知问题和[迁移/回滚说明](upgrade-and-rollback.md)已更新；
- [ ] 中英文 README 的安装命令在干净机器验证；

## 软件证据

- [ ] 后端测试、静态检查和迁移测试通过；
- [ ] 前端类型、lint、单元测试与构建通过；
- [ ] Playwright 新手路线通过；
- [ ] 独立性扫描确认没有依赖本地 LeRobot checkout；
- [ ] 从上一版本备份、升级、迁移和回滚演练完成；
- [ ] 诊断包检查确认不包含密钥、数据库、数据集或模型；

## 硬件证据

- [ ] `tests/hil/CHECKLIST.md` 中目标平台和能力有签名记录；
- [ ] SO-101 Pro Leader 5V / Follower 12V 电压门、停止、断连与异常退出已验证；
- [ ] 目标相机组合、USB 拓扑和长时间采集已验证；
- [ ] 数据采集 → 质检 → ACT → 真机推理形成可追溯闭环；

## GitHub Release

- [ ] 上传源码包和 `.sha256`；
- [ ] Release 正文包含变更、兼容矩阵、已知问题和迁移说明；
- [ ] 未完成项不得以 stable/v1.0 发布。

# 贡献指南

感谢参与 ArmCanvas。UI 和新手文档以中文为第一语言；重要公共文档同时维护英文摘要。请让每个变更保持可理解、安全、可复现。

## 开始开发

```bash
git clone https://github.com/NeOLZZ/armcanvas.git
cd armcanvas
./scripts/install.sh --env armcanvas
./scripts/dev.sh armcanvas
```

不要将本地 LeRobot checkout 放入 `PYTHONPATH`，也不要提交 Token、数据集、模型、设备序列号、诊断 ZIP 或本地绝对路径。

## 提交变更

1. 先创建 Issue 描述用户问题、安全影响和验收方式；
2. 一个 PR 聚焦一个主题，数据库变化必须添加可升级和可降级的 Alembic 迁移；
3. API 变化后重新生成 `backend/openapi.json` 与 `frontend/src/api/schema.d.ts`；
4. 硬件能力必须有 Mock/契约测试，并在 `tests/hil/CHECKLIST.md` 留出真实硬件记录；
5. 新增真实动作时必须经过后端安全门、结构化配置、资源锁和受监管子进程；
6. 更新用户文档、兼容矩阵和 `CHANGELOG.md`。

推荐提交信息使用简短中文或 Conventional Commits，例如 `feat(camera): 增加 RealSense 深度预检`。

## 检查命令

```bash
./scripts/verify_phase6.sh armcanvas
```

涉及真实硬件的测试不得在普通 CI 自动运行。请在 PR 中只勾选实际完成的 HIL 项，并附已脱敏的环境摘要。

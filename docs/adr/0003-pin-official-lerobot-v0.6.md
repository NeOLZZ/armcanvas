# ADR-0003：锁定官方 LeRobot v0.6.0 并拒绝本地源码串用

- 状态：已接受
- 日期：2026-07-20

## 背景

用户机器已有 Python 3.10 + LeRobot 0.4.4 的 editable 环境。当前官方稳定版 LeRobot v0.6.0 要求 Python 3.12，API、CLI 和数据集实现都已经发生变化。复用旧环境会造成不可解释的版本漂移。

## 决策

- Phase 0/首个兼容目标是官方 tag `v0.6.0`；
- 项目使用 Python 3.12 专属环境；
- `backend[lerobot]` 锁到官方 v0.6.0 对应 commit
  `30da8e687a6dfc617fcd94afc367ac7071c376ce`，而不是引用用户已有 checkout；
- `constraints-phase0.txt` 固化首发 Ubuntu/NVIDIA 环境中验收过的关键依赖解析；
- 启动时检查模块 origin、editable `direct_url.json` 和 `sys.path`；
- 如果来源位于 `~/lerobot` 或显式禁止目录，拒绝启动真实适配器；
- 支持范围声明为 `>=0.6.0,<0.7.0`，新增 patch 版本必须先通过适配器契约测试。

## 影响

- 教程中的 Python 3.10/旧命令只作为迁移参考；
- 上游升级必须显式修改依赖、兼容矩阵和测试证据；
- Mock 模式不要求安装 LeRobot，方便无硬件贡献者开发。

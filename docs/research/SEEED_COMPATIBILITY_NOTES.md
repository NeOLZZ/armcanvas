# Seeed 教程与 LeRobot v0.6.0 兼容说明

- 复核日期：2026-07-20
- 对照教程：[Seeed Studio SO-ARM100/SO-ARM101 入门教程](https://wiki.seeedstudio.com/cn/lerobot_so100m_new/)
- ArmCanvas 基线：[Hugging Face LeRobot v0.6.0](https://github.com/huggingface/lerobot/tree/v0.6.0)

## 结论

Seeed 教程描述的业务流程仍可作为中文学习路径参考，但安装基线不能直接复制到
ArmCanvas。教程页面一方面标注已更新到最新版，另一方面仍要求 Python 3.10、克隆
`Seeed-Projects/lerobot` 到 `~/lerobot` 并 editable 安装；官方 LeRobot v0.6.0 的
包元数据要求 Python 3.12。ArmCanvas 因此保留教程的流程语义和硬件安全提示，具体
命令、参数和依赖则以经过探针确认的官方 v0.6.0 为准。

## 差异清单

| 主题 | Seeed 教程当前写法 | ArmCanvas Phase 0 决策 |
| --- | --- | --- |
| Python | 3.10 | 3.12，实测 3.12.13 |
| LeRobot 来源 | 克隆 Seeed 仓库到 `~/lerobot`，editable 安装 | 官方 tag v0.6.0，专属环境中的非 editable wheel |
| FFmpeg | 建议 conda 7.x，出错时锁 7.1.1 | 直接锁 7.1.1，已验证 |
| 端口发现 | `lerobot-find-port`，要求用户拔线并按回车 | 原生只读枚举 + USB 序列号；后续向导再做可解释的角色绑定 |
| 串口权限 | 教程故障提示使用 `sudo chmod 666 /dev/ttyACM*` | 诊断 `dialout` 组并要求重新登录，不放宽所有用户权限 |
| 设备路径 | 示例直接使用 `/dev/ttyACM0/1` | 保存硬件指纹，每次运行重新验证路径映射 |
| 相机 | 示例常直接填写 index `0`、`2` | 先枚举名称/节点并显式预览，再生成配置 |
| 主要 CLI | setup、calibrate、teleoperate、record、train | v0.6.0 中仍存在，参数由适配器按当前版本生成 |
| 评估 | 主要通过 `lerobot-record --policy.path=...` 录评估数据 | 保留该闭环，同时评估 `lerobot-eval`/`lerobot-rollout` 的适用边界 |
| 数据与缓存 | 默认跟随 LeRobot/Hugging Face 用户缓存 | 使用 ArmCanvas 独立数据、缓存和配置目录，再显式同步 Hub |
| RealSense/Orbbec | 教程已有大量配置示例 | 不纳入 v0.1 首发；先完成 SO101 + OpenCV 纵向闭环 |

## 已实测的 CLI 行为

官方 v0.6.0 环境中，setup motors、calibrate、teleoperate、record、replay、train、eval、
dataset viz、dataset edit 和 rollout 等入口均能正常输出帮助。`lerobot-find-port` 是例外：
传入 `--help` 仍会直接扫描端口并进入拔线交互，最终在无标准输入时抛出 `EOFError`。

这进一步确认了端口发现不应作为普通 CLI 长任务直接暴露给前端。ArmCanvas 会先用原生
探针返回结构化设备列表、权限和序列号；需要区分 Leader/Follower 时，再提供带上下文、
可撤销的拔插向导。

## 必须保留的硬件安全信息

- SO101 Standard 的电源均为 5V；
- SO101 Pro 的 Leader 使用 5V，Follower 使用 12V；
- USB 不为电机供电，电机电源与 USB 连接是两件事；
- 初始化舵机 ID 时必须按提示保证驱动板一次只连接目标舵机；
- SO101 Leader 的部分减速比与 SO100 不同，不能把两种装配配置混用。

这些信息在正式向导中必须变成用户明确确认的安全检查点，不能只放在帮助文本里。

## 后续实现原则

1. 不复制教程里的长命令，而是把流程语义映射到版本化配置模型；
2. 页面同时显示“为什么”“检测结果”“下一步”和可审阅的命令预览；
3. 发现教程与已安装 LeRobot 不一致时，以 capability probe 和适配器契约为准；
4. 新增上游版本前，重新跑 CLI/API 探针、Mock 流程和硬件回归；
5. 教程中的临时排错命令不能自动以 root 身份执行。

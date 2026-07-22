#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

export ARMCANVAS_HARDWARE_WRITES_ENABLED=false
export WANDB_MODE=disabled
"$ROOT_DIR/scripts/verify_phase5.sh" "$ENV_NAME"

echo "Phase 6 软件验收完成。本脚本不会打开相机、修改 USBFS、运行 GPU 训练或驱动机械臂。"
echo "干净机、发布与 HIL 步骤请按 docs/reports/PHASE_6_PENDING_ACCEPTANCE.md 手动执行。"

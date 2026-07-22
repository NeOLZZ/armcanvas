#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

export ARMCANVAS_HARDWARE_WRITES_ENABLED=false
export WANDB_MODE=disabled
"$ROOT_DIR/scripts/verify_phase4.sh" "$ENV_NAME"

echo "Phase 5 软件验收完成。本脚本不会启动 GPU 训练、下载模型、上传内容或驱动机械臂。"
echo "训练与真机步骤请按 docs/reports/PHASE_5_PENDING_ACCEPTANCE.md 手动执行。"

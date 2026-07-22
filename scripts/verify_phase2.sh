#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

export ARMCANVAS_HARDWARE_WRITES_ENABLED=false
"$ROOT_DIR/scripts/verify_phase1.sh" "$ENV_NAME"

echo "Phase 2 软件验收完成，本脚本不打开串口、摄像头或运行机械臂。"
echo "真机步骤请严格按 docs/reports/PHASE_2_PENDING_ACCEPTANCE.md 手动执行。"

#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

export ARMCANVAS_HARDWARE_WRITES_ENABLED=false
"$ROOT_DIR/scripts/verify_phase2.sh" "$ENV_NAME"

echo "Phase 3 软件验收完成，本脚本不打开串口、摄像头、不运行机械臂，也不上传数据。"
echo "数据与真机步骤请按 docs/reports/PHASE_3_PENDING_ACCEPTANCE.md 手动执行。"

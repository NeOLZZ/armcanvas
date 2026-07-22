#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

export ARMCANVAS_HARDWARE_WRITES_ENABLED=false
"$ROOT_DIR/scripts/verify_phase3.sh" "$ENV_NAME"

echo "Phase 4 软件验收完成。本脚本不会运行派生任务、打开视频或驱动机械臂。"
echo "数据与真机回放步骤请按 docs/reports/PHASE_4_PENDING_ACCEPTANCE.md 手动执行。"

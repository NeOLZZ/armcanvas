#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"
REPORT_PATH="$ROOT_DIR/phase0-report.json"

conda run -n "$ENV_NAME" python -m pip check
conda run -n "$ENV_NAME" pytest "$ROOT_DIR/backend/tests"
conda run -n "$ENV_NAME" ruff check "$ROOT_DIR/backend/src" "$ROOT_DIR/backend/tests"
conda run -n "$ENV_NAME" armcanvas-doctor --output "$REPORT_PATH"
conda run -n "$ENV_NAME" armcanvas-mock-flow --delay 0
conda run -n "$ENV_NAME" armcanvas-task-smoke --cancel-after 0.1

echo "Phase 0 自动验证完成。诊断报告：$REPORT_PATH"

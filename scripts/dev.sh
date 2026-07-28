#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"
API_PID=""
WEB_PID=""

export ARMCANVAS_HARDWARE_WRITES_ENABLED=true

cleanup() {
  trap - EXIT INT TERM
  for pid in "$WEB_PID" "$API_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait "$WEB_PID" "$API_PID" 2>/dev/null || true
}

trap cleanup EXIT
trap 'exit 130' INT TERM

"$ROOT_DIR/scripts/dev_backend.sh" "$ENV_NAME" &
API_PID=$!
"$ROOT_DIR/scripts/dev_frontend.sh" &
WEB_PID=$!

echo "ArmCanvas 已启动："
echo "  前端：http://127.0.0.1:5173"
echo "  API： http://127.0.0.1:8000/api/docs"
echo "按 Ctrl+C 同时停止前后端。"

set +e
wait -n "$API_PID" "$WEB_PID"
STATUS=$?
set -e
exit "$STATUS"

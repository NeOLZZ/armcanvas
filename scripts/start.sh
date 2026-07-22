#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="armcanvas"
HARDWARE_MODE="false"
HOST="127.0.0.1"
API_PID=""
WEB_PID=""

while (($#)); do
  case "$1" in
    --env) ENV_NAME="${2:?--env 需要环境名}"; shift 2 ;;
    --host) HOST="${2:?--host 需要监听地址}"; shift 2 ;;
    --confirm-real-hardware) HARDWARE_MODE="true"; shift ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
done

if [[ ! "$HOST" =~ ^[A-Za-z0-9.:_-]+$ ]]; then
  echo "错误：监听地址包含不允许的字符。" >&2
  exit 2
fi
if [[ "$HOST" != "127.0.0.1" && "$HOST" != "localhost" && "$HOST" != "::1" ]]; then
  echo "警告：当前版本没有多用户认证。只允许在可信局域网和防火墙保护下使用非回环监听。" >&2
fi

if [[ "$HARDWARE_MODE" == "true" ]]; then
  if ! id -nG | grep -qw dialout; then
    echo "错误：当前用户不在 dialout 组，不能启用真实硬件模式。" >&2
    exit 3
  fi
  echo "真实硬件模式：请再次确认电压、工作区和物理断电；每次动作仍需在页面确认。"
fi

cleanup() {
  trap - EXIT INT TERM
  for pid in "$WEB_PID" "$API_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then kill "$pid" 2>/dev/null || true; fi
  done
  wait "$WEB_PID" "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT TERM

cd "$ROOT_DIR"
ARMCANVAS_ALLOWED_ORIGINS="${ARMCANVAS_ALLOWED_ORIGINS:-http://127.0.0.1:4173,http://localhost:4173}" \
  ARMCANVAS_HARDWARE_WRITES_ENABLED="$HARDWARE_MODE" \
  ARMCANVAS_HOST="$HOST" \
  conda run --no-capture-output -n "$ENV_NAME" armcanvas-api &
API_PID=$!
npm --prefix frontend run preview -- --host "$HOST" &
WEB_PID=$!
echo "ArmCanvas：前端 http://$HOST:4173 · API http://$HOST:8000/api/docs"
wait -n "$API_PID" "$WEB_PID"

#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"
CONFIRMATION="${2:-}"

if [[ "$CONFIRMATION" != "--confirm-real-hardware" ]]; then
  echo "已拒绝启动真实硬件模式。" >&2
  echo "请先断电检查 Standard（双臂 5V）或 Pro（Leader 5V、Follower 12V）供电，清空工作区并准备物理断电。" >&2
  echo "确认后运行：./scripts/dev_hardware.sh $ENV_NAME --confirm-real-hardware" >&2
  exit 2
fi

if ! id -nG | grep -qw dialout; then
  echo "错误：当前用户不在 dialout 组，不能访问 SO-101 串口。" >&2
  echo "请执行 sudo usermod -aG dialout \"$USER\" 后完整注销并重新登录。" >&2
  exit 3
fi

export ARMCANVAS_HARDWARE_WRITES_ENABLED=true
exec "$ROOT_DIR/scripts/dev.sh" "$ENV_NAME"

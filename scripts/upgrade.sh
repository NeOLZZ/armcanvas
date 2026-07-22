#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="armcanvas"
if [[ "${1:-}" == "--env" ]]; then ENV_NAME="${2:?--env 需要环境名}"; fi

DATA_HOME="${ARMCANVAS_DATA_HOME:-$HOME/.local/share/armcanvas}"
BACKUP_ROOT="$DATA_HOME/backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
echo "升级前请确认 ArmCanvas 前后端已经停止；脚本不会终止正在运行的任务。"
mkdir -p "$BACKUP_ROOT"
if [[ -e "$DATA_HOME/armcanvas.db" ]]; then
  cp -p "$DATA_HOME/armcanvas.db" "$BACKUP_ROOT/armcanvas-$STAMP.db"
fi
find "$DATA_HOME" -type f \( -name 'armcanvas-*.json' -o -name 'resolved-config.json' \) \
  -print0 2>/dev/null | tar --null -T - -czf "$BACKUP_ROOT/manifests-$STAMP.tar.gz" 2>/dev/null || true

if [[ -d "$ROOT_DIR/.git" ]]; then
  if [[ -n "$(git -C "$ROOT_DIR" status --porcelain)" ]]; then
    echo "错误：源码目录有未提交修改。备份已完成，但为避免覆盖修改，升级已停止。" >&2
    exit 1
  fi
  git -C "$ROOT_DIR" pull --ff-only
fi

"$ROOT_DIR/scripts/install.sh" --env "$ENV_NAME"
echo "升级完成。数据库迁移将在下一次启动时自动执行。备份位于：$BACKUP_ROOT"

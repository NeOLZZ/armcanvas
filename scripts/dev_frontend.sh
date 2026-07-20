#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ ! -d "$ROOT_DIR/frontend/node_modules" ]]; then
  echo "错误：前端依赖尚未安装，请先运行 ./scripts/bootstrap_phase1.sh。" >&2
  exit 1
fi

cd "$ROOT_DIR/frontend"
exec npm run dev

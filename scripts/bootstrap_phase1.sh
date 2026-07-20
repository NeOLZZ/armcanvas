#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

"$ROOT_DIR/scripts/bootstrap_phase0.sh" "$ENV_NAME"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "错误：未找到 Node.js/npm，请先安装 Node.js 22 LTS。" >&2
  exit 1
fi

NODE_MAJOR="$(node --version | sed -E 's/^v([0-9]+).*/\1/')"
if (( NODE_MAJOR < 22 )); then
  echo "错误：ArmCanvas 需要 Node.js 22 或更高版本，当前为 $(node --version)。" >&2
  exit 1
fi

npm --prefix "$ROOT_DIR/frontend" ci
ARMCANVAS_CONDA_ENV="$ENV_NAME" npm --prefix "$ROOT_DIR/frontend" run api:generate
npm --prefix "$ROOT_DIR/frontend" exec -- playwright install chromium

echo "Phase 1 环境已准备完成：Python=$ENV_NAME，前端依赖与 Chromium 已安装。"
echo "启动开发服务：$ROOT_DIR/scripts/dev.sh $ENV_NAME"

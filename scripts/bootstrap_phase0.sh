#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

if ! command -v conda >/dev/null 2>&1; then
  echo "错误：未找到 conda，请先安装 Miniforge 或 Miniconda。" >&2
  exit 1
fi

if ! conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  conda create -n "$ENV_NAME" -c conda-forge python=3.12 ffmpeg=7.1.1 -y
fi

conda run -n "$ENV_NAME" python -m pip install \
  --upgrade \
  --constraint "$ROOT_DIR/backend/constraints-phase0.txt" \
  pip setuptools wheel
conda run -n "$ENV_NAME" python -m pip install \
  --constraint "$ROOT_DIR/backend/constraints-phase0.txt" \
  -e "$ROOT_DIR/backend[dev,lerobot]"

echo "Phase 0 环境已准备完成：$ENV_NAME"
echo "运行验证：$ROOT_DIR/scripts/verify_phase0.sh $ENV_NAME"

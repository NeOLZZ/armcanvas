#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="armcanvas"
WITH_REALSENSE="false"

while (($#)); do
  case "$1" in
    --env) ENV_NAME="${2:?--env 需要环境名}"; shift 2 ;;
    --with-realsense) WITH_REALSENSE="true"; shift ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
done

if ! command -v conda >/dev/null 2>&1; then
  echo "错误：未找到 conda。请先安装 Miniforge，再重新运行本脚本。" >&2
  exit 1
fi
if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "错误：需要 Node.js 22 和 npm。" >&2
  exit 1
fi
NODE_MAJOR="$(node --version | sed -E 's/^v([0-9]+).*/\1/')"
if (( NODE_MAJOR < 22 )); then
  echo "错误：需要 Node.js 22 或更高版本，当前为 $(node --version)。" >&2
  exit 1
fi

if ! conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  conda create -n "$ENV_NAME" -c conda-forge python=3.12 ffmpeg=7.1.1 -y
fi

EXTRAS="dev,lerobot"
if [[ "$WITH_REALSENSE" == "true" ]]; then
  EXTRAS="$EXTRAS,realsense"
fi
conda run -n "$ENV_NAME" python -m pip install \
  --constraint "$ROOT_DIR/backend/constraints-phase0.txt" \
  -e "$ROOT_DIR/backend[$EXTRAS]"
npm --prefix "$ROOT_DIR/frontend" ci
npm --prefix "$ROOT_DIR/frontend" run build

echo "ArmCanvas 已安装到独立 conda 环境：$ENV_NAME"
echo "启动：$ROOT_DIR/scripts/start.sh --env $ENV_NAME"
echo "ArmCanvas 只以真实硬件模式运行；启动后请在网页逐项完成供电和动作安全确认。"

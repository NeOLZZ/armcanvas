#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="armcanvas"
HOST="127.0.0.1"
API_PORT=8000
WEB_PORT=4173
API_PID=""
WEB_PID=""

usage() {
  cat <<'EOF'
用法：./scripts/start.sh [选项]

ArmCanvas 只以真实硬件模式启动。启动服务本身不会移动机械臂，
初始化、校准、遥操作、回放和模型推理仍需在网页逐次确认安全条件。

选项：
  --env NAME                  使用指定的 conda 环境（默认：armcanvas）
  --host HOST                 监听地址（默认：127.0.0.1）
  -h, --help                  显示帮助
EOF
}

fail() {
  echo "错误：$*" >&2
  exit 1
}

find_conda() {
  if command -v conda >/dev/null 2>&1; then
    command -v conda
    return
  fi
  local candidate
  for candidate in \
    "$HOME/miniforge3/bin/conda" \
    "$HOME/miniconda3/bin/conda" \
    "$HOME/anaconda3/bin/conda" \
    "/opt/conda/bin/conda"; do
    if [[ -x "$candidate" ]]; then
      echo "$candidate"
      return
    fi
  done
  return 1
}

port_is_listening() {
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    [[ -n "$(ss -H -ltn "( sport = :$port )" 2>/dev/null)" ]]
    return
  fi
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1
    return
  fi
  fail "无法检查端口，请安装 iproute2（ss）或 lsof"
}

show_listener() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null || true
  elif command -v ss >/dev/null 2>&1; then
    ss -ltnp "( sport = :$port )" 2>/dev/null || true
  fi
}

require_free_port() {
  local port="$1"
  local service="$2"
  if port_is_listening "$port"; then
    echo "错误：$service 需要的端口 $port 已被占用。" >&2
    show_listener "$port" >&2
    echo "请先停止上面的进程，再重新运行本脚本。" >&2
    exit 4
  fi
}

frontend_needs_build() {
  local output="$ROOT_DIR/frontend/dist/index.html"
  if [[ ! -f "$output" ]]; then
    return 0
  fi
  if [[ -n "$(find "$ROOT_DIR/frontend/src" -type f -newer "$output" -print -quit 2>/dev/null)" ]]; then
    return 0
  fi
  local input
  for input in \
    "$ROOT_DIR/frontend/index.html" \
    "$ROOT_DIR/frontend/package.json" \
    "$ROOT_DIR/frontend/package-lock.json" \
    "$ROOT_DIR/frontend/tsconfig.app.json" \
    "$ROOT_DIR/frontend/vite.config.ts"; do
    if [[ -f "$input" && "$input" -nt "$output" ]]; then
      return 0
    fi
  done
  return 1
}

stop_process_group() {
  local pid="$1"
  [[ -n "$pid" ]] || return
  if kill -0 -- "-$pid" 2>/dev/null; then
    kill -TERM -- "-$pid" 2>/dev/null || true
  fi
}

cleanup() {
  trap - EXIT INT TERM
  stop_process_group "$WEB_PID"
  stop_process_group "$API_PID"

  local attempt
  for attempt in {1..30}; do
    if { [[ -z "$WEB_PID" ]] || ! kill -0 -- "-$WEB_PID" 2>/dev/null; } &&
       { [[ -z "$API_PID" ]] || ! kill -0 -- "-$API_PID" 2>/dev/null; }; then
      break
    fi
    sleep 0.1
  done

  for pid in "$WEB_PID" "$API_PID"; do
    if [[ -n "$pid" ]] && kill -0 -- "-$pid" 2>/dev/null; then
      kill -KILL -- "-$pid" 2>/dev/null || true
    fi
  done
  wait "$WEB_PID" "$API_PID" 2>/dev/null || true
}

while (($#)); do
  case "$1" in
    --env)
      [[ $# -ge 2 ]] || fail "--env 需要环境名"
      ENV_NAME="$2"
      shift 2
      ;;
    --host)
      [[ $# -ge 2 ]] || fail "--host 需要监听地址"
      HOST="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "未知参数：$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ ! "$HOST" =~ ^[A-Za-z0-9.:_-]+$ ]]; then
  fail "监听地址包含不允许的字符"
fi
if [[ "$HOST" != "127.0.0.1" && "$HOST" != "localhost" && "$HOST" != "::1" ]]; then
  echo "警告：当前版本没有多用户认证，只能在可信局域网和防火墙保护下使用非回环监听。" >&2
fi

require_free_port "$API_PORT" "后端 API"
require_free_port "$WEB_PORT" "前端页面"

CONDA_BIN="$(find_conda)" || fail "未找到 conda，请先运行 ./scripts/install.sh"
command -v node >/dev/null 2>&1 || fail "未找到 Node.js，请先安装 Node.js 22 或更高版本"
command -v npm >/dev/null 2>&1 || fail "未找到 npm，请先安装 Node.js 22 或更高版本"
command -v setsid >/dev/null 2>&1 || fail "未找到 setsid，请安装 util-linux"

NODE_MAJOR="$(node --version | sed -E 's/^v([0-9]+).*/\1/')"
if ((NODE_MAJOR < 22)); then
  fail "需要 Node.js 22 或更高版本，当前为 $(node --version)"
fi

if ! "$CONDA_BIN" run -n "$ENV_NAME" python -c \
  'import shutil, sys; sys.exit(0 if shutil.which("armcanvas-api") else 1)' >/dev/null 2>&1; then
  fail "conda 环境 $ENV_NAME 不存在或尚未安装 ArmCanvas，请先运行 ./scripts/install.sh --env $ENV_NAME"
fi

VITE_BIN="$ROOT_DIR/frontend/node_modules/.bin/vite"
[[ -x "$VITE_BIN" ]] || fail "前端依赖尚未安装，请先运行 ./scripts/install.sh --env $ENV_NAME"
if frontend_needs_build; then
  echo "检测到前端源码有更新，正在构建页面……"
  npm --prefix "$ROOT_DIR/frontend" run build
fi
[[ -f "$ROOT_DIR/frontend/dist/index.html" ]] || fail "前端构建未生成 dist/index.html"

if ! id -nG | grep -qw dialout; then
  fail "当前用户不在 dialout 组。请执行 sudo usermod -aG dialout \"$USER\"，然后完整注销并重新登录"
fi
cat <<'EOF'
启动模式：真实硬件
  - SO-101 Pro：Leader 使用 5V，Follower 使用 12V
  - 启动服务本身不会移动机械臂
  - 进入具体操作页后仍需核对供电、清空工作区并准备物理断电
EOF

trap cleanup EXIT
trap 'exit 130' INT TERM

cd "$ROOT_DIR"
setsid env \
  ARMCANVAS_ALLOWED_ORIGINS="${ARMCANVAS_ALLOWED_ORIGINS:-http://127.0.0.1:$WEB_PORT,http://localhost:$WEB_PORT}" \
  ARMCANVAS_HARDWARE_WRITES_ENABLED="true" \
  ARMCANVAS_HOST="$HOST" \
  ARMCANVAS_PORT="$API_PORT" \
  "$CONDA_BIN" run --no-capture-output -n "$ENV_NAME" armcanvas-api &
API_PID=$!

setsid "$VITE_BIN" preview "$ROOT_DIR/frontend" \
  --host "$HOST" \
  --port "$WEB_PORT" \
  --strictPort &
WEB_PID=$!

echo
echo "ArmCanvas 正在启动："
echo "  前端：http://$HOST:$WEB_PORT"
echo "  API： http://$HOST:$API_PORT/api/docs"
echo "按 Ctrl+C 会同时停止前端和后端。"
echo

set +e
wait -n "$API_PID" "$WEB_PID"
STATUS=$?
set -e

if ((STATUS != 0)); then
  echo "ArmCanvas 服务异常退出（状态码：$STATUS），正在停止其余进程。" >&2
else
  echo "ArmCanvas 服务已退出，正在停止其余进程。"
fi
exit "$STATUS"

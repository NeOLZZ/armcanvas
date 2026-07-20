#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"
OPENAPI_TMP="$(mktemp)"
CLIENT_TMP="$(mktemp --suffix=.d.ts)"

cleanup() {
  rm -f "$OPENAPI_TMP" "$CLIENT_TMP"
}
trap cleanup EXIT

conda run -n "$ENV_NAME" python -m pip check
conda run -n "$ENV_NAME" pytest "$ROOT_DIR/backend/tests"
conda run -n "$ENV_NAME" ruff check "$ROOT_DIR/backend/src" "$ROOT_DIR/backend/tests"

conda run -n "$ENV_NAME" armcanvas-export-openapi --output "$OPENAPI_TMP"
cmp --silent "$OPENAPI_TMP" "$ROOT_DIR/backend/openapi.json" || {
  echo "错误：OpenAPI 文件已过期，请运行 cd frontend && npm run api:generate。" >&2
  exit 1
}

cd "$ROOT_DIR/frontend"
npx openapi-typescript "$OPENAPI_TMP" -o "$CLIENT_TMP" >/dev/null
cmp --silent "$CLIENT_TMP" src/api/schema.d.ts || {
  echo "错误：TypeScript API 类型已过期，请运行 cd frontend && npm run api:generate。" >&2
  exit 1
}
npm run typecheck
npm run lint
npm run test
npm run build
ARMCANVAS_CONDA_ENV="$ENV_NAME" npm run test:e2e

echo "Phase 1 自动验收完成：后端、API 合约、前端与浏览器流程全部通过。"

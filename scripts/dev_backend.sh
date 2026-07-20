#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="${1:-armcanvas}"

cd "$ROOT_DIR"
exec conda run --no-capture-output -n "$ENV_NAME" armcanvas-api

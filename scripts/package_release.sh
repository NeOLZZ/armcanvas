#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${1:?用法：scripts/package_release.sh v0.1.0}"
case "$VERSION" in v[0-9]*.[0-9]*.[0-9]*) ;; *) echo "版本必须形如 v0.1.0" >&2; exit 2 ;; esac

OUTPUT="$ROOT_DIR/dist/armcanvas-$VERSION-source.tar.gz"
mkdir -p "$ROOT_DIR/dist"
tar -C "$ROOT_DIR" \
  --exclude=.git --exclude=dist --exclude=frontend/node_modules \
  --exclude=frontend/test-results --exclude=frontend/playwright-report \
  --exclude=.armcanvas --exclude=artifacts --exclude=phase0-report.json \
  --exclude='.env' --exclude='.env.local' --exclude='.env.*.local' --exclude='*.db' --exclude='*.zip' \
  --exclude='__pycache__' --exclude='.pytest_cache' --exclude='.ruff_cache' \
  -czf "$OUTPUT" .
sha256sum "$OUTPUT" > "$OUTPUT.sha256"
echo "发布源码包：$OUTPUT"
echo "校验文件：$OUTPUT.sha256"

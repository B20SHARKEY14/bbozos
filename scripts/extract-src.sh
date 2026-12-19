#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
SRC_DIR="$WORK_DIR/src"
[ -d "$SRC_DIR" ] || exit 0

shopt -s nullglob
for archive in "$SRC_DIR"/*.tar.gz "$SRC_DIR"/*.tgz "$SRC_DIR"/*.tar.xz "$SRC_DIR"/*.tar.bz2 "$SRC_DIR"/*.tar.zst; do
    [ -s "$archive" ] || continue
    top_dir="$(tar -tf "$archive" 2>/dev/null | head -n 1 | cut -d/ -f1 || true)"
    if [ -n "$top_dir" ] && [ ! -d "$SRC_DIR/$top_dir" ]; then
        echo "  [AUTO-EXTRACT] $(basename "$archive") -> src/$top_dir"
        tar -xf "$archive" -C "$SRC_DIR"
    fi
done

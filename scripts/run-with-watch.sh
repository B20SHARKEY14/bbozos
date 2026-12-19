#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
LOG_FILE="$WORK_DIR/build/build-all-arches.log"
mkdir -p "$WORK_DIR/build"

if [ $# -eq 0 ]; then
    echo "Usage: $0 <command...>" >&2
    exit 1
fi

: > "$LOG_FILE"
"$@" >"$LOG_FILE" 2>&1 &
BUILD_PID=$!

cleanup() {
    if kill -0 "$BUILD_PID" 2>/dev/null; then
        kill "$BUILD_PID" 2>/dev/null || true
        wait "$BUILD_PID" 2>/dev/null || true
    fi
}
trap cleanup INT TERM

if [ -t 1 ]; then
    python3 "$WORK_DIR/scripts/build-watch.py" "$LOG_FILE" --pid "$BUILD_PID" || true
fi

set +e
wait "$BUILD_PID"
RC=$?
set -e

python3 "$WORK_DIR/scripts/build-summary.py" "$LOG_FILE" || true
exit "$RC"

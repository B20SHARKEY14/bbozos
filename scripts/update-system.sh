#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
cd "$WORK_DIR"

MODE="${1:-all}"

echo "========================================================"
echo "  bbozos GNU/Linux Automated Source & Build Updater"
echo "========================================================"

echo "=== [1/5] Checking upstream for newer package releases ==="
python3 "$WORK_DIR/scripts/update-sources.py" --latest
python3 "$WORK_DIR/scripts/prune-sources.py"

echo "=== [2/5] Verifying & fetching updated source archives ==="
"$WORK_DIR/scripts/check-sources.sh"
"$WORK_DIR/scripts/bootstrap.sh" --fetch
[ -x "$WORK_DIR/scripts/extract-src.sh" ] && "$WORK_DIR/scripts/extract-src.sh"

echo "=== [3/5] Rebuilding updated packages with live watchdog ==="
KVER="$(awk -F'|' '$1=="linux"{print $2}' "$WORK_DIR/configs/sources.conf")"
if [ -n "$KVER" ] && [ ! -d "$WORK_DIR/src/build-linux-x86_64" ]; then
    rm -f "$WORK_DIR"/bzImage* "$WORK_DIR"/Image-* "$WORK_DIR"/zImage-*
fi

if [ "$MODE" = "x86_64" ]; then
    python3 "$WORK_DIR/scripts/build-watch.py" --run env ARCH=x86_64 "$WORK_DIR/scripts/bootstrap.sh" --build
else
    python3 "$WORK_DIR/scripts/build-watch.py" --run "$WORK_DIR/scripts/bootstrap.sh" --all-arches
fi

if [ -x "$WORK_DIR/scripts/build-uefi-tools.sh" ]; then
    python3 "$WORK_DIR/scripts/build-watch.py" --run "$WORK_DIR/scripts/build-uefi-tools.sh"
fi

echo "=== [4/5] Running multi-architecture ELF & rootfs audit ==="
"$WORK_DIR/scripts/audit-all-arches.sh"

echo "=== [5/5] Refreshing README.md ==="
python3 "$WORK_DIR/scripts/update-readme.py"

echo "[PASS] bbozos GNU/Linux source & build update complete!"

#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"

echo "========================================================"
echo "  bbozos GNU/Linux Multi-Architecture Verification"
echo "========================================================"

# Full recursive dependency audit on x86_64 rootfs
"$WORK_DIR/scripts/audit-rootfs.sh"

echo ""
echo "=== Foreign & Host Architecture ELF Machine Verification ==="
declare -A EXPECTED_ELF=(
    [x86_64]="Advanced Micro Devices X86-64"
    [aarch64]="AArch64"
    [riscv64]="RISC-V"
    [armv7h]="ARM"
    [i686]="Intel 80386"
    [ppc64le]="PowerPC64"
)

for arch in x86_64 aarch64 riscv64 armv7h i686 ppc64le; do
    source "$WORK_DIR/configs/arch/${arch}.conf"
    sr="$WORK_DIR/$SYSROOT"
    kp="$WORK_DIR/$KERNEL_OUT"
    pac="$sr/usr/bin/pacman"

    [ -s "$kp" ] || { echo "  [FAIL] $arch: missing kernel $KERNEL_OUT" >&2; exit 1; }
    [ -x "$pac" ] || { echo "  [FAIL] $arch: missing $SYSROOT/usr/bin/pacman" >&2; exit 1; }

    mach="$(readelf -h "$pac" 2>/dev/null | awk -F: '/Machine:/{gsub(/^[ \t]+/, "", $2); print $2}')"
    exp="${EXPECTED_ELF[$arch]}"
    if [[ "$mach" != *"$exp"* ]]; then
        echo "  [FAIL] $arch: expected ELF machine '$exp', got '$mach'" >&2
        exit 1
    fi
    printf "  [OK]   %-8s | kernel: %-18s | pacman ELF: %s\n" "$arch" "$KERNEL_OUT" "$mach"
done

echo ""
echo "[PASS] All 6 target architectures verified!"

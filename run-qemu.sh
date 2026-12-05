#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOTFS_DIR="$WORK_DIR/rootfs"
KERNEL="$WORK_DIR/bzImage"
INITRD_OUT="$WORK_DIR/initrd.img"
ISO_OUT="$WORK_DIR/bbozos-x86_64.iso"

echo "[1/3] Verifying /sbin/init -> systemd..."
mkdir -p "$ROOTFS_DIR/sbin"
ln -sf /usr/lib/systemd/systemd "$ROOTFS_DIR/sbin/init"
chmod +x "$ROOTFS_DIR/init"

echo "[2/3] Packing rootfs into initrd.img (keeping GCC + systemd)..."
(
    cd "$ROOTFS_DIR"
    find . \
        -not -path './usr/share/man*' \
        -not -path './usr/share/doc*' \
        -not -path './usr/share/info*' \
        -print0 | cpio --null -o --format=newc 2>/dev/null | gzip -1 > "$INITRD_OUT"
)
ls -lh "$INITRD_OUT"

KVM_ARGS=()
if [[ -w /dev/kvm ]]; then
    KVM_ARGS=(-enable-kvm -cpu host)
fi

if [[ "${1:-}" == "--iso" ]]; then
    echo "[3/3] Building and booting UEFI ISO via OVMF..."
    "$WORK_DIR/make-iso.sh"
    OVMF_BIN="$(dpkg -L ovmf | grep -E 'OVMF(_CODE)?\.(fd|4m\.fd)$' | head -n 1)"
    exec qemu-system-x86_64 \
        "${KVM_ARGS[@]}" \
        -bios "$OVMF_BIN" \
        -m 4G -smp 2 \
        -cdrom "$ISO_OUT" -boot d \
        -netdev user,id=net0 -device e1000,netdev=net0 \
        -vga std -display gtk
fi

APPEND="rdinit=/init console=tty1"
DISPLAY_ARGS=(-vga std -display gtk)
if [[ "${1:-}" == "--serial" ]]; then
    APPEND="rdinit=/init console=tty1 console=ttyS0"
    DISPLAY_ARGS=(-nographic)
fi

echo "[3/3] Booting bzImage + initrd.img directly in QEMU..."
exec qemu-system-x86_64 \
    "${KVM_ARGS[@]}" \
    -m 4G \
    -smp 2 \
    -kernel "$KERNEL" \
    -initrd "$INITRD_OUT" \
    -append "$APPEND" \
    -netdev user,id=net0 \
    -device e1000,netdev=net0 \
    "${DISPLAY_ARGS[@]}"

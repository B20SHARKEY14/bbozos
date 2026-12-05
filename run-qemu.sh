#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOTFS_DIR="$WORK_DIR/rootfs"
INITRD_OUT="$WORK_DIR/initrd.img"
ISO_OUT="$WORK_DIR/bbozos-x86_64.iso"

echo "[1/4] Verifying /sbin/init -> systemd..."
mkdir -p "$ROOTFS_DIR/sbin"
ln -sf /usr/lib/systemd/systemd "$ROOTFS_DIR/sbin/init"
chmod +x "$ROOTFS_DIR/init"

echo "[2/4] Packing rootfs into initrd.img..."
(
    cd "$ROOTFS_DIR"
    find . -print0 | cpio --null -ov --format=newc 2>/dev/null | gzip -1 > "$INITRD_OUT"
)
ls -lh "$INITRD_OUT"

echo "[3/4] Building bootable ISO via make-iso.sh..."
"$WORK_DIR/make-iso.sh"

if [[ "${1:-}" == "--serial" ]]; then
    sed -i 's|console=tty1|console=tty1 console=ttyS0|g' "$WORK_DIR/iso/boot/grub/grub.cfg"
    sed -i 's|quiet loglevel=0||g' "$WORK_DIR/iso/boot/grub/grub.cfg"
    grub-mkrescue -o "$ISO_OUT" "$WORK_DIR/iso"
fi

echo "[4/4] Launching bbozos GNU/Linux in QEMU..."
KVM_ARGS=()
if [[ -w /dev/kvm ]]; then
    KVM_ARGS=(-enable-kvm -cpu host)
fi

DISPLAY_ARGS=(-vga std -display gtk)
if [[ "${1:-}" == "--serial" ]]; then
    DISPLAY_ARGS=(-nographic)
fi

exec qemu-system-x86_64 \
    "${KVM_ARGS[@]}" \
    -m 2G \
    -smp 2 \
    -cdrom "$ISO_OUT" \
    -boot d \
    -netdev user,id=net0 \
    -device e1000,netdev=net0 \
    "${DISPLAY_ARGS[@]}"

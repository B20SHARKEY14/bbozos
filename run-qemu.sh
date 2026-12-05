#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOTFS_DIR="$WORK_DIR/rootfs"
KERNEL="$WORK_DIR/bzImage"
INITRD_OUT="$WORK_DIR/initrd.img"
ISO_OUT="$WORK_DIR/bbozos-x86_64.iso"

echo "========================================"
echo "  bbozos GNU/Linux Build & QEMU Runner  "
echo "========================================"
echo "WORK_DIR : $WORK_DIR"
echo "ROOTFS   : $ROOTFS_DIR"
echo "KERNEL   : $KERNEL ($(du -h "$KERNEL" | cut -f1))"

echo ""
echo "[1/4] Checking /init and /sbin/init symlinks..."
mkdir -pv "$ROOTFS_DIR/sbin"
ln -sfv /usr/lib/systemd/systemd "$ROOTFS_DIR/sbin/init"
chmod -v +x "$ROOTFS_DIR/init"
ls -lh "$ROOTFS_DIR/init" "$ROOTFS_DIR/sbin/init" "$ROOTFS_DIR/usr/lib/systemd/systemd"

echo ""
echo "[2/4] Counting files and packing rootfs into initrd.img (keeping GCC + systemd)..."
FILE_COUNT=$(find "$ROOTFS_DIR" -not -path '*/usr/share/man*' -not -path '*/usr/share/doc*' -not -path '*/usr/share/info*' | wc -l)
echo "Total entries to pack: $FILE_COUNT"

(
    cd "$ROOTFS_DIR"
    find . \
        -not -path './usr/share/man*' \
        -not -path './usr/share/doc*' \
        -not -path './usr/share/info*' \
        -print0 \
    | cpio --null -o --format=newc --verbose 2>&1 \
    | awk 'NR % 500 == 0 { printf "\r  Packed %d / '"$FILE_COUNT"' files...", NR } END { printf "\r  Packed %d files total.\n", NR }' \
    > /dev/null
)

# Actually write the compressed cpio archive with live byte counter (pv if installed, else cpio status)
(
    cd "$ROOTFS_DIR"
    if command -v pv >/dev/null 2>&1; then
        find . \
            -not -path './usr/share/man*' \
            -not -path './usr/share/doc*' \
            -not -path './usr/share/info*' \
            -print0 | cpio --null -o --format=newc 2>/dev/null | pv -N "cpio->gzip" | gzip -1 > "$INITRD_OUT"
    else
        echo "  Running cpio + gzip -1 (this takes a few seconds with GCC included)..."
        find . \
            -not -path './usr/share/man*' \
            -not -path './usr/share/doc*' \
            -not -path './usr/share/info*' \
            -print0 | cpio --null -o --format=newc --dot | gzip -1 > "$INITRD_OUT"
        echo ""
    fi
)
ls -lh "$INITRD_OUT"

KVM_ARGS=()
if [[ -w /dev/kvm ]]; then
    KVM_ARGS=(-enable-kvm -cpu host)
    echo "[3/4] KVM acceleration: ENABLED (/dev/kvm)"
else
    echo "[3/4] KVM acceleration: DISABLED (software emulation)"
fi

if [[ "${1:-}" == "--iso" ]]; then
    echo ""
    echo "[4/4] Building UEFI ISO via make-iso.sh (verbose)..."
    mkdir -pv "$WORK_DIR/iso/boot/grub"
    cp -v "$KERNEL" "$WORK_DIR/iso/boot/bzImage"
    cp -v "$INITRD_OUT" "$WORK_DIR/iso/boot/initrd.img"

    cat << 'GRUBEOF' > "$WORK_DIR/iso/boot/grub/grub.cfg"
set timeout=3
set default=0

menuentry "Boot bbozos GNU/Linux (Verbose)" {
    linux /boot/bzImage rdinit=/init systemd.show_status=true loglevel=7 console=tty1
    initrd /boot/initrd.img
}
GRUBEOF

    grub-mkrescue --verbose -o "$ISO_OUT" "$WORK_DIR/iso"
    ls -lh "$ISO_OUT"

    OVMF_BIN="$(dpkg -L ovmf | grep -E 'OVMF(_CODE)?\.(fd|4m\.fd)$' | head -n 1)"
    echo "OVMF Firmware: $OVMF_BIN"
    set -x
    exec qemu-system-x86_64 \
        "${KVM_ARGS[@]}" \
        -bios "$OVMF_BIN" \
        -m 4G -smp 2 \
        -cdrom "$ISO_OUT" -boot d \
        -netdev user,id=net0 -device e1000,netdev=net0 \
        -vga std -display gtk
fi

APPEND="rdinit=/init systemd.show_status=true loglevel=7 console=tty1"
DISPLAY_ARGS=(-vga std -display gtk)
if [[ "${1:-}" == "--serial" ]]; then
    APPEND="rdinit=/init systemd.show_status=true loglevel=7 console=tty1 console=ttyS0"
    DISPLAY_ARGS=(-nographic)
fi

echo ""
echo "[4/4] Launching QEMU with exact command:"
set -x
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

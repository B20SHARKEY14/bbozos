#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
ROOTFS_DIR="$WORK_DIR/rootfs"
STAGE_DIR="$WORK_DIR/.initrd-stage"
KERNEL="$WORK_DIR/bzImage"
INITRD_OUT="$WORK_DIR/initrd.img"
ISO_OUT="$WORK_DIR/bbozos-x86_64.iso"

echo "[1/4] Verifying /sbin/init -> systemd..."
mkdir -pv "$ROOTFS_DIR/sbin" "$ROOTFS_DIR/tmp"
chmod 1777 "$ROOTFS_DIR/tmp"
ln -sfv /usr/lib/systemd/systemd "$ROOTFS_DIR/sbin/init"
chmod -v +x "$ROOTFS_DIR/init"
ldconfig -r "$ROOTFS_DIR"

echo "[2/4] Staging rootfs and stripping debug symbols (keeps full GCC + systemd)..."
rm -rf "$STAGE_DIR"
cp -a "$ROOTFS_DIR" "$STAGE_DIR"
rm -rf "$STAGE_DIR/usr/share/man" "$STAGE_DIR/usr/share/doc" "$STAGE_DIR/usr/share/info"

find "$STAGE_DIR" -type f \( -executable -o -name "*.so*" \) -exec strip --strip-unneeded {} + 2>/dev/null || true
echo "Staged rootfs unpacked size: $(du -sh "$STAGE_DIR" | cut -f1)"

echo "[3/4] Creating /dev nodes under fakeroot and packing initrd.img..."
fakeroot -- bash -c '
    cd "'"$STAGE_DIR"'"
    mkdir -p dev
    mknod -m 666 dev/null c 1 3
    mknod -m 666 dev/zero c 1 5
    mknod -m 600 dev/console c 5 1
    mknod -m 666 dev/tty c 5 0
    mknod -m 666 dev/urandom c 1 9
    chown -R 0:0 .
    find . -print0 | cpio --null -o --format=newc --dot | gzip -1 > "'"$INITRD_OUT"'"
    echo ""
'
rm -rf "$STAGE_DIR"
ls -lh "$INITRD_OUT"

KVM_ARGS=()
if [[ -w /dev/kvm ]]; then
    KVM_ARGS=(-enable-kvm -cpu host)
fi

APPEND="rdinit=/init rootflags=size=5G quiet loglevel=3 systemd.show_status=false console=tty1"
DISPLAY_ARGS=(-vga std -display gtk)
if [[ "${1:-}" == "--serial" ]]; then
    APPEND="rdinit=/init rootflags=size=5G systemd.show_status=true loglevel=7 console=tty1 console=ttyS0"
    DISPLAY_ARGS=(-nographic)
fi

echo "[4/4] Launching QEMU with 6G RAM and rootflags=size=5G..."
set -x
exec qemu-system-x86_64 \
    "${KVM_ARGS[@]}" \
    -m 8G \
    -smp 2 \
    -kernel "$KERNEL" \
    -initrd "$INITRD_OUT" \
    -append "$APPEND" \
    -netdev user,id=net0 \
    -device e1000,netdev=net0 \
    "${DISPLAY_ARGS[@]}"

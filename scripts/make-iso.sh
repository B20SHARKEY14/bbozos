#!/bin/sh
set -e

WORK_DIR="$HOME/my-gnu-linux"
ISO_DIR="$WORK_DIR/iso"
OUT_ISO="$WORK_DIR/bbozos-x86_64.iso"

mkdir -p "$ISO_DIR/boot/grub"
cp "$WORK_DIR/bzImage" "$ISO_DIR/boot/bzImage"
cp "$WORK_DIR/initrd.img" "$ISO_DIR/boot/initrd.img"

cat << 'GRUBEOF' > "$ISO_DIR/boot/grub/grub.cfg"
set timeout=3
set default=0

menuentry "Boot bbozos GNU/Linux" {
    linux /boot/bzImage rdinit=/init quiet loglevel=0 console=tty1
    initrd /boot/initrd.img
}
GRUBEOF

grub-mkrescue -o "$OUT_ISO" "$ISO_DIR"
ls -lh "$OUT_ISO"

#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
ISO_DIR="$WORK_DIR/iso"
OUT_ISO="$WORK_DIR/bbozos-x86_64.iso"
EFI_BOOT_BIN="$WORK_DIR/rootfs/usr/lib/systemd/boot/efi/systemd-bootx64.efi"

[ -s "$WORK_DIR/bzImage" ] || { echo "Missing $WORK_DIR/bzImage" >&2; exit 1; }
[ -s "$WORK_DIR/initrd.img" ] || { echo "Missing $WORK_DIR/initrd.img" >&2; exit 1; }
[ -s "$EFI_BOOT_BIN" ] || { echo "Missing $EFI_BOOT_BIN (build systemd-boot first)" >&2; exit 1; }

rm -rf "$ISO_DIR"
mkdir -p "$ISO_DIR/boot/grub" "$ISO_DIR/EFI/BOOT" "$ISO_DIR/loader/entries"

cp "$WORK_DIR/bzImage" "$ISO_DIR/boot/bzImage"
cp "$WORK_DIR/initrd.img" "$ISO_DIR/boot/initrd.img"

# 1. Legacy BIOS GRUB config
cat << 'GRUBEOF' > "$ISO_DIR/boot/grub/grub.cfg"
set timeout=3
set default=0

menuentry "Boot bbozos GNU/Linux" {
    linux /boot/bzImage rdinit=/init quiet loglevel=0 console=tty1
    initrd /boot/initrd.img
}
GRUBEOF

# 2. UEFI systemd-boot files on ISO root + FAT32 ESP image (efiboot.img)
cp "$EFI_BOOT_BIN" "$ISO_DIR/EFI/BOOT/BOOTX64.EFI"

cat << 'LOADEREOF' > "$ISO_DIR/loader/loader.conf"
default bbozos.conf
timeout 3
console-mode max
editor yes
LOADEREOF

cat << 'ENTRYEOF' > "$ISO_DIR/loader/entries/bbozos.conf"
title   bbozos GNU/Linux (Live UEFI)
linux   /boot/bzImage
initrd  /boot/initrd.img
options rdinit=/init quiet loglevel=0 console=tty1
ENTRYEOF

# Create 64 MiB FAT32 EFI System Partition image for El Torito UEFI boot
EFI_IMG="$ISO_DIR/boot/efiboot.img"
EFI_MB=$(( $(du -sm "$WORK_DIR/bzImage" "$WORK_DIR/initrd.img" | awk '{s+=$1} END{print s}') + 32 ))
dd if=/dev/zero of="$EFI_IMG" bs=1M count="$EFI_MB" status=none
mkfs.fat -F 32 -n BBOZOS_ESP "$EFI_IMG" >/dev/null
mmd -i "$EFI_IMG" ::/EFI ::/EFI/BOOT ::/loader ::/loader/entries ::/boot
mcopy -i "$EFI_IMG" "$EFI_BOOT_BIN" ::/EFI/BOOT/BOOTX64.EFI
mcopy -i "$EFI_IMG" "$ISO_DIR/loader/loader.conf" ::/loader/loader.conf
mcopy -i "$EFI_IMG" "$ISO_DIR/loader/entries/bbozos.conf" ::/loader/entries/bbozos.conf
mcopy -i "$EFI_IMG" "$WORK_DIR/bzImage" ::/boot/bzImage
mcopy -i "$EFI_IMG" "$WORK_DIR/initrd.img" ::/boot/initrd.img

# Build hybrid BIOS + UEFI bootable ISO
grub-mkrescue -o "$OUT_ISO" "$ISO_DIR" \
  -- -eltorito-alt-boot -e boot/efiboot.img -no-emul-boot -isohybrid-gpt-basdat

ls -lh "$OUT_ISO"

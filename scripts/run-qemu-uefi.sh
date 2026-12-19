#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
OVMF_CODE="/usr/share/OVMF/OVMF_CODE_4M.fd"
OVMF_VARS_SRC="/usr/share/OVMF/OVMF_VARS_4M.fd"
OVMF_VARS="$WORK_DIR/build/OVMF_VARS_4M.fd"
DISK_IMG="$WORK_DIR/build/bbozos-uefi-disk.qcow2"

[ -f "$OVMF_CODE" ] || { echo "Missing $OVMF_CODE (install ovmf)" >&2; exit 1; }
[ -f "$WORK_DIR/bbozos-x86_64.iso" ] || "$WORK_DIR/scripts/make-iso.sh"

mkdir -p "$WORK_DIR/build"
[ -f "$OVMF_VARS" ] || cp "$OVMF_VARS_SRC" "$OVMF_VARS"
[ -f "$DISK_IMG" ] || qemu-img create -f qcow2 "$DISK_IMG" 8G >/dev/null

KVM_FLAG=""
[ -w /dev/kvm ] && KVM_FLAG="-enable-kvm"

exec qemu-system-x86_64 \
  $KVM_FLAG \
  -m 2048 \
  -smp 4 \
  -drive if=pflash,format=raw,readonly=on,file="$OVMF_CODE" \
  -drive if=pflash,format=raw,file="$OVMF_VARS" \
  -cdrom "$WORK_DIR/bbozos-x86_64.iso" \
  -drive file="$DISK_IMG",format=qcow2,if=virtio \
  -boot d \
  -vga std \
  -netdev user,id=net0 \
  -device virtio-net-pci,netdev=net0

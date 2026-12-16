#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." WORK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}"/..)" && pwd)"WORK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}"/..)" && pwd)" pwd)}"
SYSROOT="$WORK_DIR/rootfs"
LIB_PATHS="$SYSROOT/lib:$SYSROOT/lib64:$SYSROOT/usr/lib:$SYSROOT/usr/lib64:$SYSROOT/usr/lib/x86_64-linux-gnu:$SYSROOT/usr/lib/systemd"

echo "========================================================"
echo "  bbozos GNU/Linux Full System & Shared Library Audit   "
echo "========================================================"
echo "Branch  : $(git -C "$WORK_DIR" branch --show-current)"
echo "Rootfs  : $SYSROOT ($(du -sh "$SYSROOT" | cut -f1))"
echo ""

echo "=== [1/4] Core Binary Presence Check ==="
MISSING=0
for bin in \
    bash ls cp mv rm mkdir cat grep sed gawk find xargs \
    gcc g++ ld as ar make bison gperf \
    systemctl journalctl networkctl udevadm \
    ip ss agetty mount umount blkid lsblk fdisk \
    nano plymouth plymouthd clear tput ps top ping tar gzip xz
do
    found=$(find "$SYSROOT/bin" "$SYSROOT/sbin" "$SYSROOT/usr/bin" "$SYSROOT/usr/sbin" -name "$bin" 2>/dev/null | head -n 1)
    if [ -n "$found" ]; then
        printf "  [OK]      %-14s -> %s\n" "$bin" "${found#$SYSROOT}"
    else
        printf "  [MISSING] %-14s\n" "$bin"
        MISSING=$((MISSING + 1))
    fi
done

echo ""
echo "=== [2/4] Shared Library (ELF NEEDED) Audit ==="
BROKEN_LIBS=0
while IFS= read -r -d '' elf; do
    if file "$elf" | grep -q "dynamically linked"; then
        while IFS= read -r lib; do
            found_lib=0
            IFS=':' read -ra DIRS <<< "$LIB_PATHS"
            for d in "${DIRS[@]}"; do
                if [ -e "$d/$lib" ]; then
                    found_lib=1
                    break
                fi
            done
            if [ "$found_lib" -eq 0 ]; then
                echo "  [BROKEN LIB] ${elf#$SYSROOT} -> missing $lib"
                BROKEN_LIBS=$((BROKEN_LIBS + 1))
            fi
        done < <(readelf -d "$elf" 2>/dev/null | awk -F'[][]' '/NEEDED/ {print $2}')
    fi
done < <(find "$SYSROOT/bin" "$SYSROOT/sbin" "$SYSROOT/usr/bin" "$SYSROOT/usr/sbin" "$SYSROOT/usr/lib/systemd" -type f -print0 2>/dev/null)

if [ "$BROKEN_LIBS" -eq 0 ]; then
    echo "  [OK] All dynamically linked binaries resolve 100% of their .so dependencies!"
fi

echo ""
echo "=== [3/4] ld.so.cache Verification ==="
if [ -f "$SYSROOT/etc/ld.so.cache" ]; then
    echo "  [OK] /etc/ld.so.cache exists ($(ls -lh "$SYSROOT/etc/ld.so.cache" | awk '{print $5}'))"
else
    echo "  [WARN] /etc/ld.so.cache missing! Run: ldconfig -r $SYSROOT"
fi

echo ""
echo "=== [4/4] Summary ==="
echo "  Missing CLI binaries : $MISSING"
echo "  Broken .so links     : $BROKEN_LIBS"

echo "=== [TLS] OpenSSL, cURL & CA Bundle ==="
for bin in /usr/bin/openssl /usr/bin/curl; do
  if [ -x "$WORK_DIR/rootfs$bin" ]; then
    echo "  [OK]      $bin"
  else
    echo "  [MISSING] $bin"
  fi
done
if [ -s "$WORK_DIR/rootfs/etc/ssl/certs/ca-certificates.crt" ]; then
  echo "  [OK]      /etc/ssl/certs/ca-certificates.crt"
else
  echo "  [MISSING] /etc/ssl/certs/ca-certificates.crt"
fi

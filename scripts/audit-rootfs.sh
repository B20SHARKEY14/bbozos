#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
SYSROOT="$WORK_DIR/rootfs"
CONF_FILE="$WORK_DIR/configs/audit-deps.conf"
LIB_PATHS="$SYSROOT/lib:$SYSROOT/lib64:$SYSROOT/usr/lib:$SYSROOT/usr/lib64:$SYSROOT/usr/lib/x86_64-linux-gnu:$SYSROOT/usr/lib/systemd:$SYSROOT/usr/lib64/gconv"

echo "========================================================"
echo "  bbozos GNU/Linux Recursive Rootfs & Dependency Audit  "
echo "========================================================"
echo "Branch  : $(git -C "$WORK_DIR" branch --show-current 2>/dev/null || echo unknown)"
echo "Rootfs  : $SYSROOT ($(du -sh "$SYSROOT" | cut -f1))"
echo "Config  : ${CONF_FILE#$WORK_DIR/}"
echo ""

echo "=== [1/4] Required Dependencies Check (configs/audit-deps.conf) ==="
MISSING=0
if [ ! -f "$CONF_FILE" ]; then
    echo "  [ERROR] Missing config file: $CONF_FILE"
    exit 1
fi

while IFS= read -r raw_line || [ -n "$raw_line" ]; do
    line="${raw_line%%#*}"
    line="$(echo "$line" | xargs)"
    [ -z "$line" ] && continue

    kind="${line%%:*}"
    val="${line#*:}"

    case "$kind" in
        bin)
            found=$(find "$SYSROOT/bin" "$SYSROOT/sbin" "$SYSROOT/usr/bin" "$SYSROOT/usr/sbin" "$SYSROOT/usr/local/bin" "$SYSROOT/usr/local/sbin" \
                \( -type f -o -type l \) -name "$val" 2>/dev/null | head -n 1)
            if [ -n "$found" ]; then
                printf "  [OK]      bin:%-16s -> %s\n" "$val" "${found#$SYSROOT}"
            else
                printf "  [MISSING] bin:%-16s\n" "$val"
                MISSING=$((MISSING + 1))
            fi
            ;;
        path)
            target="$SYSROOT$val"
            if [ -L "$target" ] || [ -s "$target" ] || [ -d "$target" ]; then
                printf "  [OK]      path:%s\n" "$val"
            else
                printf "  [MISSING] path:%s\n" "$val"
                MISSING=$((MISSING + 1))
            fi
            ;;
        lib)
            found_lib=0
            IFS=':' read -ra DIRS <<< "$LIB_PATHS"
            for d in "${DIRS[@]}"; do
                if [ -e "$d/$val" ]; then
                    printf "  [OK]      lib:%-16s -> %s\n" "$val" "${d#$SYSROOT}/$val"
                    found_lib=1
                    break
                fi
            done
            if [ "$found_lib" -eq 0 ]; then
                printf "  [MISSING] lib:%-16s\n" "$val"
                MISSING=$((MISSING + 1))
            fi
            ;;
        *)
            echo "  [WARN]    Unknown rule in audit-deps.conf: $line"
            ;;
    esac
done < "$CONF_FILE"

echo ""
echo "=== [2/4] Recursive ELF Shared Library (NEEDED) Audit ==="
ELF_SCANNED=0
BROKEN_LIBS=0
while IFS= read -r -d '' elf; do
    # Check ELF magic bytes (\x7fELF) fast without spawning file(1) per file
    magic=$(head -c 4 "$elf" 2>/dev/null | od -An -tx1 | tr -d ' \n')
    [ "$magic" = "7f454c46" ] || continue
    ELF_SCANNED=$((ELF_SCANNED + 1))

    while IFS= read -r lib; do
        [ -z "$lib" ] && continue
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
done < <(find "$SYSROOT" \
    \( -path "$SYSROOT/usr/share" -o -path "$SYSROOT/usr/include" -o -path "$SYSROOT/usr/src" -o -path "$SYSROOT/home" -o -path "$SYSROOT/var" \) -prune \
    -o -type f -print0 2>/dev/null)

echo "  Scanned $ELF_SCANNED ELF binaries/libraries recursively across rootfs."
if [ "$BROKEN_LIBS" -eq 0 ]; then
    echo "  [OK] All dynamically linked ELFs resolve 100% of their .so dependencies!"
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
echo "  ELF binaries audited : $ELF_SCANNED"
echo "  Missing dependencies : $MISSING"
echo "  Broken .so links     : $BROKEN_LIBS"

[ "$MISSING" -eq 0 ] && [ "$BROKEN_LIBS" -eq 0 ]

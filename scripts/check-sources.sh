#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
CONF_FILE="$WORK_DIR/configs/sources.conf"
BOOT_FILE="$WORK_DIR/scripts/bootstrap.sh"

echo "========================================================"
echo "  bbozos GNU/Linux Upstream Source URL Verification"
echo "========================================================"

# Collect unique URLs from configs/sources.conf and scripts/bootstrap.sh
mapfile -t URLS < <(
    {
        [ -f "$CONF_FILE" ] && awk -F'|' '!/^#/ && NF>=4 {print $4}' "$CONF_FILE"
        [ -f "$BOOT_FILE" ] && grep -Eo 'https?://[^"'\'' )]+' "$BOOT_FILE" || true
    } | awk '!seen[$0]++'
)

if [ "${#URLS[@]}" -eq 0 ]; then
    echo "No source URLs found."
    exit 1
fi

FAIL=0
for url in "${URLS[@]}"; do
    # Use HEAD first; fall back to a 1-byte Range GET if server blocks HEAD
    meta="$(curl -sIL --connect-timeout 10 --max-time 20 -o /dev/null -w '%{http_code}|%{size_download}|%{url_effective}' "$url" || echo '000|0|')"
    code="${meta%%|*}"
    rest="${meta#*|}"
    size="${rest%%|*}"

    if [ "$code" != "200" ]; then
        meta="$(curl -sL -r 0-0 --connect-timeout 10 --max-time 20 -o /dev/null -w '%{http_code}|%{size_download}|%{url_effective}' "$url" || echo '000|0|')"
        code="${meta%%|*}"
    fi

    if [ "$code" = "200" ] || [ "$code" = "206" ]; then
        printf "  [OK   %s] %s\n" "$code" "$url"
    else
        printf "  [FAIL %s] %s\n" "$code" "$url"
        FAIL=$((FAIL + 1))
    fi
done

echo "--------------------------------------------------------"
echo "Total URLs checked : ${#URLS[@]}"
echo "Failed URLs        : $FAIL"
[ "$FAIL" -eq 0 ]

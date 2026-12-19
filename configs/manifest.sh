#!/usr/bin/env bash
MANIFEST_FILE="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}/configs/sources.conf"

pkg_ver() {
    awk -F'|' -v p="$1" '!/^#/ && $1==p {print $2; exit}' "$MANIFEST_FILE"
}

pkg_archive() {
    awk -F'|' -v p="$1" '!/^#/ && $1==p {print $3; exit}' "$MANIFEST_FILE"
}

pkg_url() {
    awk -F'|' -v p="$1" '!/^#/ && $1==p {print $4; exit}' "$MANIFEST_FILE"
}

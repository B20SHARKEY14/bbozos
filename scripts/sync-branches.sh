#!/usr/bin/env bash
set -euo pipefail

# Prevent recursive invocation when post-commit runs
[ "${BBOZOS_SYNCING:-0}" = "1" ] && exit 0
export BBOZOS_SYNCING=1

WORK_DIR="${MESON_SOURCE_ROOT:-$(git rev-parse --show-toplevel)}"
cd "$WORK_DIR"

SRC_BRANCH="$(git branch --show-current)"
[ -n "$SRC_BRANCH" ] || exit 0

TARGET_BRANCHES=(main nightly beta stable developer)

# Read base X.Y.Z version from the source commit's meson.build
BASE_VER="$(python3 -c '
import re
from pathlib import Path
s = Path("meson.build").read_text()
m = re.search(r"project\(\s*\x27bbozos\x27.*?version:\s*\x27([0-9]+\.[0-9]+\.[0-9]+)", s, re.S)
print(m.group(1) if m else "4.3.0")
')"

channel_for_branch() {
    case "$1" in
        main|stable) echo "stable" ;;
        beta)        echo "beta" ;;
        nightly)     echo "nightly" ;;
        developer)   echo "dev" ;;
        *)           echo "$1" ;;
    esac
}

apply_branch_metadata() {
    local branch="$1"
    local chan
    chan="$(channel_for_branch "$branch")"
    local full_ver="${BASE_VER}-${chan}"

    sed -i -E "s/^[[:space:]]*version:[[:space:]]*'[^']+'/  version: '${full_ver}'/" meson.build
    if [ -f rootfs/etc/os-release ]; then
        sed -i -E "s/^VERSION=.*/VERSION=\"${full_ver}\"/" rootfs/etc/os-release
        sed -i -E "s/^PRETTY_NAME=.*/PRETTY_NAME=\"bbozos GNU\/Linux ${full_ver}\"/" rootfs/etc/os-release
    fi
    if [ -f pkgbuilds/bbozos-base/PKGBUILD ]; then
        sed -i -E "s/^pkgver=.*/pkgver=${BASE_VER}/" pkgbuilds/bbozos-base/PKGBUILD
    fi
    if [ -f scripts/update-readme.py ]; then
        python3 scripts/update-readme.py >/dev/null
    fi
}

echo "=== Syncing '${SRC_BRANCH}' (v${BASE_VER}) across branches ==="

for br in "${TARGET_BRANCHES[@]}"; do
    [ "$br" = "$SRC_BRANCH" ] && continue
    git show-ref --verify --quiet "refs/heads/${br}" || continue

    git checkout -q "$br"
    # Merge shared changes while letting source commit win conflicts, then re-apply branch version
    if ! git merge --no-edit -X theirs "$SRC_BRANCH" -m "chore(sync): merge ${SRC_BRANCH} into ${br} (preserve ${br} channel)"; then
        git checkout --theirs .
        git add -A
        git commit --no-verify -m "chore(sync): merge ${SRC_BRANCH} into ${br} (preserve ${br} channel)"
    fi

    apply_branch_metadata "$br"
    if ! git diff --quiet; then
        git add meson.build README.md
        [ -f rootfs/etc/os-release ] && git add rootfs/etc/os-release
        [ -f pkgbuilds/bbozos-base/PKGBUILD ] && git add pkgbuilds/bbozos-base/PKGBUILD
        git commit --no-verify -m "chore(sync): keep ${br} channel metadata (${BASE_VER}-$(channel_for_branch "$br"))"
    fi
    echo "  [SYNCED] ${br} -> ${BASE_VER}-$(channel_for_branch "$br")"
done

git checkout -q "$SRC_BRANCH"

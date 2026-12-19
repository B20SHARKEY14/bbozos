#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
cd "$WORK_DIR"

CMD="${1:-}"

current_base_ver() {
    python3 -c '
import re
from pathlib import Path
s = Path("meson.build").read_text()
m = re.search(r"project\(\s*\x27bbozos\x27.*?version:\s*\x27([0-9]+\.[0-9]+\.[0-9]+)", s, re.S)
print(m.group(1) if m else "4.3.0")
'
}

set_version() {
    local full_ver="$1"
    local base_ver="${full_ver%%-*}"
    sed -i -E "s/^[[:space:]]*version:[[:space:]]*'[^']+'/  version: '${full_ver}'/" meson.build
    [ -f rootfs/etc/os-release ] && sed -i -E "s/^VERSION=.*/VERSION=\"${full_ver}\"/" rootfs/etc/os-release
    [ -f rootfs/etc/os-release ] && sed -i -E "s/^PRETTY_NAME=.*/PRETTY_NAME=\"bbozos GNU\/Linux ${full_ver}\"/" rootfs/etc/os-release
    [ -f pkgbuilds/bbozos-base/PKGBUILD ] && sed -i -E "s/^pkgver=.*/pkgver=${base_ver}/" pkgbuilds/bbozos-base/PKGBUILD
    python3 scripts/update-readme.py
}

case "$CMD" in
    bump-patch)
        base="$(current_base_ver)"
        IFS='.' read -r maj min pat <<< "$base"
        next_base="${maj}.${min}.$((pat + 1))"
        branch="$(git branch --show-current)"
        chan="${branch:-nightly}"
        [ "$chan" = "developer" ] && chan="dev"
        next_ver="${next_base}-${chan}"
        set_version "$next_ver"
        git add meson.build README.md
        [ -f rootfs/etc/os-release ] && git add rootfs/etc/os-release
        [ -f pkgbuilds/bbozos-base/PKGBUILD ] && git add pkgbuilds/bbozos-base/PKGBUILD
        git commit -m "chore(release): bump version to ${next_ver}"
        git tag -a "v${next_ver}" -m "bbozos GNU/Linux v${next_ver}"
        git push origin "$branch" --follow-tags
        ;;

    promote-beta)
        git fetch origin
        base="$(git show nightly:meson.build | python3 -c 'import re,sys; m=re.search(r"version:\s*\x27([0-9]+\.[0-9]+\.[0-9]+)", sys.stdin.read()); print(m.group(1))')"
        git checkout beta
        git pull --ff-only origin beta || true
        git merge --no-ff nightly -m "chore(release): promote v${base} from nightly to beta"
        set_version "${base}-beta"
        git add meson.build README.md
        [ -f rootfs/etc/os-release ] && git add rootfs/etc/os-release
        [ -f pkgbuilds/bbozos-base/PKGBUILD ] && git add pkgbuilds/bbozos-base/PKGBUILD
        git commit -m "chore(release): set beta version to ${base}-beta"
        git tag -f -a "v${base}-beta" -m "bbozos GNU/Linux v${base}-beta"
        git push origin beta
        git push --force origin tag "v${base}-beta"
        ;;

    promote-stable)
        git fetch origin
        base="$(git show beta:meson.build | python3 -c 'import re,sys; m=re.search(r"version:\s*\x27([0-9]+\.[0-9]+\.[0-9]+)", sys.stdin.read()); print(m.group(1))')"
        git checkout stable
        git pull --ff-only origin stable || true
        git merge --no-ff beta -m "chore(release): promote v${base} from beta to stable"
        set_version "${base}-stable"
        git add meson.build README.md
        [ -f rootfs/etc/os-release ] && git add rootfs/etc/os-release
        [ -f pkgbuilds/bbozos-base/PKGBUILD ] && git add pkgbuilds/bbozos-base/PKGBUILD
        git commit -m "chore(release): release v${base}-stable"
        git tag -f -a "v${base}-stable" -m "bbozos GNU/Linux v${base}-stable"
        git push origin stable
        git push --force origin tag "v${base}-stable"
        ;;

    *)
        echo "Usage: $0 <bump-patch|promote-beta|promote-stable>" >&2
        exit 1
        ;;
esac

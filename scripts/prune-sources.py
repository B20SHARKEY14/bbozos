#!/usr/bin/env python3
import os
import re
import shutil
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent).resolve()
CONF = ROOT / "configs" / "sources.conf"
SRC_DIR = ROOT / "src"

def parse_manifest() -> dict[str, tuple[str, str]]:
    active: dict[str, tuple[str, str]] = {}
    if not CONF.is_file():
        return active
    for raw in CONF.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        parts = line.split("|")
        if len(parts) >= 3:
            name, ver, archive = parts[0].strip(), parts[1].strip(), parts[2].strip()
            active[name] = (ver, archive)
    return active

def main() -> None:
    if not SRC_DIR.is_dir():
        return
    active = parse_manifest()
    keep_archives = {arch for _, arch in active.values()}

    # Match <pkg>-<version>.tar.* or <pkg>-<version> directories
    ver_item_re = re.compile(r"^([a-z0-9_+.-]+?)-([0-9][0-9a-zA-Z._-]*?)(\.tar\.[a-z0-9]+|\.tgz|\.zip)?$")

    removed = 0
    for entry in sorted(SRC_DIR.iterdir()):
        name = entry.name
        if name.startswith("build-"):
            # If a package version changed, prune stale build-<pkg>-* directories when new source dir isn't built yet
            continue

        m = ver_item_re.match(name)
        if not m:
            continue

        pkg, ver, ext = m.groups()
        if pkg not in active:
            continue

        cur_ver, cur_archive = active[pkg]
        if ext:
            if name != cur_archive and name not in keep_archives:
                print(f"  [PRUNE ARCHIVE] {name} (active: {cur_archive})")
                entry.unlink()
                removed += 1
        elif entry.is_dir():
            expected_dir = f"{pkg}-{cur_ver}"
            if name != expected_dir and ver != cur_ver:
                print(f"  [PRUNE SRC DIR] {name}/ (active: {expected_dir}/)")
                shutil.rmtree(entry, ignore_errors=True)
                if pkg == "linux":
                    for kimg in ROOT.glob("*Image*"):
                        if kimg.is_file():
                            print(f"  [PRUNE KERNEL]  {kimg.name}")
                            kimg.unlink()
                b_pat = f"build-{pkg}"
                for bdir in SRC_DIR.glob(f"{b_pat}*"):
                    if bdir.is_dir():
                        print(f"  [PRUNE BUILD]   {bdir.name}/")
                        shutil.rmtree(bdir, ignore_errors=True)
                removed += 1

    print(f"Pruned {removed} obsolete source archive(s)/directory(ies).")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent)

def run_git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    except Exception:
        return ""

def parse_meson() -> tuple[str, list[str]]:
    text = (ROOT / "meson.build").read_text()
    m = re.search(r"project\(\s*'bbozos'.*?version:\s*'([^']+)'", text, re.S)
    version = m.group(1) if m else "4.2.0-nightly"
    targets = re.findall(r"run_target\(\s*'([^']+)'", text)
    return version, targets

def parse_sources() -> dict[str, str]:
    versions: dict[str, str] = {}
    conf = ROOT / "configs/sources.conf"
    if not conf.exists():
        return versions
    for raw in conf.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) >= 2:
            versions[parts[0].strip()] = parts[1].strip()
    return versions

def count_audit_rules() -> int:
    conf = ROOT / "configs/audit-deps.conf"
    if not conf.exists():
        return 0
    return sum(
        1 for raw in conf.read_text().splitlines()
        if raw.split("#", 1)[0].strip()
    )

def main() -> None:
    version, targets = parse_meson()
    vers = parse_sources()
    audit_count = count_audit_rules()
    branch = run_git("branch", "--show-current") or "nightly"
    tags = [t for t in run_git("tag", "-l", "v*", "--sort=-creatordate").splitlines() if t][:6]
    updated_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    target_descriptions = {
        "fetch": "Downloads & extracts all upstream tarballs listed in `configs/sources.conf` into `src/`",
        "bootstrap": "Builds kernel headers, `bzImage`, TLS stack, and `pacman` into `rootfs/`",
        "kernel": "Compiles `bzImage` (`Linux " + vers.get("linux", "7.3.7") + "`) using `configs/kernel.config`",
        "audit": f"Validates all {audit_count} rules in `configs/audit-deps.conf` and recursively audits every ELF `.so` in `rootfs/`",
        "qemu": "Packs `initrd.img` from `rootfs/` and boots `bbozos GNU/Linux` in QEMU with KVM (`--serial` supported)",
        "iso": "Builds the bootable hybrid BIOS + UEFI ISO image (`bbozos-x86_64.iso`)",
        "readme": "Regenerates `README.md` from `meson.build`, `configs/sources.conf`, and `configs/audit-deps.conf`",
    }

    target_lines = "\n".join(
        f"- **`ninja -C build {t}`** — {target_descriptions.get(t, f'Runs `{t}` target')}"
        for t in targets
    )

    source_rows = "\n".join(
        f"| `{pkg}` | `{ver}` |" for pkg, ver in vers.items()
    )

    recent_tags_md = ", ".join(f"`{t}`" for t in tags) if tags else "`v4.2.0-nightly`"

    readme = f"""# bbozos GNU/Linux

A custom-built **x86_64 GNU/Linux** distribution built from source with **Linux {vers.get('linux', '7.3.7')}**, **glibc {vers.get('glibc', '2.44')} & GCC {vers.get('gcc', '16.2.0')}**, **systemd {vers.get('systemd', '263')}**, **`pacman {vers.get('pacman', '7.1.0')}`**, **OpenSSL {vers.get('openssl', '4.1.1')} + cURL {vers.get('curl', '8.24.0')}**, and a **`systemd`-synced full-width `fbcon` boot progress bar**.

- **Active Branch:** `{branch}` | **Current Version:** `{version}` | **Auto-Updated:** `{updated_date}`
- **Recent Tags:** {recent_tags_md}

---

## Release Channels & Versioning (`v4.2.X[-rcN]-<channel>`)

Promotion pipeline: **`nightly` → `beta` → `stable`**, with **`developer`** maintained in parallel for SDK/debug-exclusive tooling.

| Channel | Tag / Version Format | Role & Promotion Criteria |
| :--- | :--- | :--- |
| **`nightly`** | `v4.2.0-nightly`, `v4.2.0-rc1-nightly` | Primary integration branch for completed `feat/*`, `fix/*`, and `chore/*` work that compiles cleanly and passes `ninja -C build audit`. |
| **`beta`** | `v4.2.0-beta`, `v4.2.0-rc1-beta` | Feature-frozen release candidates promoted from `nightly` once QEMU boot, `pacman -Sy`, `makepkg`, and ISO builds pass end-to-end. Bugfixes only (`v4.2.XX`). |
| **`stable`** | `v4.2.0-stable` | Production milestone releases promoted from a verified `beta` candidate (never carries `-rc` tags). |
| **`developer`** | `v4.2.0-dev`, `v4.2.0-rc1-dev` | Syncs the base release plus exclusive developer/debugging tools, headers, and `PKGBUILD` templates not shipped in `beta` or `stable`. |

- Patch releases and quick fixes bump the third segment (`v4.2.1`, `v4.2.2`, …, `v4.2.XX`) across `<version>[-rcN]-<channel>`.
- Pushing any `v*` tag automatically publishes a GitHub Release via `.github/workflows/release.yml`.

---

## Quick Start & Ninja Targets

Because large upstream archives (`src/`) and compiled rootfs binaries (`rootfs/usr/bin`, `rootfs/usr/lib`, `bzImage`, `initrd.img`) are excluded from Git, configure Meson once and run the workflow targets:

```bash
meson setup build
ninja -C build fetch
ninja -C build bootstrap
ninja -C build audit
```

{target_lines}

---

## Package Management (`pacman` / `bozopkg`)

- **`pacman -Sy`** (`bozopkg -Sy`) — Sync package databases from `/etc/pacman.d/mirrorlist`.
- **`pacman -S <pkg>`** (`bozopkg -S <pkg>`) — Install packages into `bbozos`.
- **`makepkg -f` + `pacman -U <pkg>.pkg.tar.*`** — Build custom packages from `pkgbuilds/` (configured in `/etc/makepkg.conf` to use `/usr/src/{{sources,makepkg,packages}}`).
- **`pkgbuilds/bbozos-base/PKGBUILD`** — Meta-package declaring `provides=(...)` for all source-compiled base components so `pacman` resolves dependencies without overwriting custom base libraries.

---

## Tracked Upstream Sources (`configs/sources.conf`)

| Package | Version |
| :--- | :--- |
{source_rows}
"""

    (ROOT / "README.md").write_text(readme)
    print(f"Updated README.md (version={version}, packages={len(vers)}, audit_rules={audit_count})")

if __name__ == "__main__":
    main()

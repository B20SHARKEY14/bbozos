# bbozos GNU/Linux

A custom-built **x86_64 GNU/Linux** distribution built from source with **Linux 7.3.10**, **glibc 2.44 & GCC 16.2.0**, **systemd 263-rc2**, **`pacman 7.1.0`**, **OpenSSL 4.1.1 + cURL 8.24.0**, and a **`systemd`-synced full-width `fbcon` boot progress bar**.

- **Active Branch:** `developer` | **Current Version:** `4.3.0-dev` | **Auto-Updated:** `2026-12-19`
- **Recent Tags:** `v4.3.0-nightly`, `v4.2.8-beta`, `v4.2.8-nightly`, `v4.2.7-nightly`, `v4.2.6-nightly`, `v4.2.4-nightly`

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

- **`ninja -C build fetch`** — Downloads & extracts all upstream tarballs listed in `configs/sources.conf` into `src/`
- **`ninja -C build bootstrap`** — Builds kernel headers, `bzImage`, TLS stack, and `pacman` into `rootfs/`
- **`ninja -C build build-arch`** — Runs `build-arch` target
- **`ninja -C build build-all-arches`** — Runs `build-all-arches` target
- **`ninja -C build build-summary`** — Runs `build-summary` target
- **`ninja -C build watch`** — Runs `watch` target
- **`ninja -C build kernel`** — Compiles `bzImage` (`Linux 7.3.10`) using `configs/kernel.config`
- **`ninja -C build audit`** — Validates all 56 rules in `configs/audit-deps.conf` and recursively audits every ELF `.so` in `rootfs/`
- **`ninja -C build audit-all`** — Runs `audit-all` target
- **`ninja -C build clean-builds`** — Runs `clean-builds` target
- **`ninja -C build qemu`** — Packs `initrd.img` from `rootfs/` and boots `bbozos GNU/Linux` in QEMU with KVM (`--serial` supported)
- **`ninja -C build iso`** — Builds the bootable hybrid BIOS + UEFI ISO image (`bbozos-x86_64.iso`)
- **`ninja -C build readme`** — Regenerates `README.md` from `meson.build`, `configs/sources.conf`, and `configs/audit-deps.conf`
- **`ninja -C build bump-patch`** — Runs `bump-patch` target
- **`ninja -C build promote-beta`** — Runs `promote-beta` target
- **`ninja -C build promote-stable`** — Runs `promote-stable` target
- **`ninja -C build build-uefi-tools`** — Runs `build-uefi-tools` target
- **`ninja -C build sync-branches`** — Runs `sync-branches` target
- **`ninja -C build check-sources`** — Runs `check-sources` target
- **`ninja -C build update-sources`** — Runs `update-sources` target
- **`ninja -C build qemu-uefi`** — Runs `qemu-uefi` target
- **`ninja -C build update`** — Runs `update` target
- **`ninja -C build update-x86_64`** — Runs `update-x86_64` target

---

## Package Management (`pacman` / `bozopkg`)

- **`pacman -Sy`** (`bozopkg -Sy`) — Sync package databases from `/etc/pacman.d/mirrorlist`.
- **`pacman -S <pkg>`** (`bozopkg -S <pkg>`) — Install packages into `bbozos`.
- **`makepkg -f` + `pacman -U <pkg>.pkg.tar.*`** — Build custom packages from `pkgbuilds/` (configured in `/etc/makepkg.conf` to use `/usr/src/{sources,makepkg,packages}`).
- **`pkgbuilds/bbozos-base/PKGBUILD`** — Meta-package declaring `provides=(...)` for all source-compiled base components so `pacman` resolves dependencies without overwriting custom base libraries.

---

## Tracked Upstream Sources (`configs/sources.conf`)

| Package | Version |
| :--- | :--- |
| `linux` | `7.3.10` |
| `glibc` | `2.44` |
| `binutils` | `2.47` |
| `gcc` | `16.2.0` |
| `bash` | `5.3` |
| `coreutils` | `9.12` |
| `gawk` | `5.4.2` |
| `grep` | `3.12` |
| `sed` | `4.10` |
| `findutils` | `4.11.0` |
| `tar` | `1.35` |
| `gzip` | `1.15` |
| `xz` | `5.8.5` |
| `zstd` | `1.6.0` |
| `zlib` | `1.4` |
| `ncurses` | `6.6` |
| `make` | `4.4.1` |
| `bison` | `3.8.2` |
| `gperf` | `3.3` |
| `gettext` | `1.0` |
| `nano` | `9.4` |
| `util-linux` | `2.42.4` |
| `iproute2` | `7.3.0` |
| `iputils` | `20250605` |
| `libcap` | `2.78` |
| `libxcrypt` | `4.5.2` |
| `elfutils` | `0.197` |
| `systemd` | `263-rc2` |
| `libarchive` | `3.8.11` |
| `nettle` | `4.0` |
| `openssl` | `4.1.1` |
| `curl` | `8.24.0` |
| `pacman` | `7.1.0` |
| `dosfstools` | `4.2` |
| `e2fsprogs` | `1.47.4` |
| `pacman-contrib` | `1.13.1` |

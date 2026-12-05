# bbozos GNU/Linux

A custom-built **x86_64 GNU/Linux** distribution built from source with **Linux 7.3.7**, **GNU Coreutils & GCC 16.2 toolchain**, **systemd 263**, **Plymouth**, and **`bozopkg`**.

## Release Channels
- **`main` (`stable`)** — Verified stable releases (`v0.4.0.0`)
- **`developer`** — Stable base OS + full developer toolchain (`gcc`, `g++`, `make`, `bison`, headers)
- **`beta`** — Testing builds with slight uncertainties
- **`nightly`** — Experimental features and early prototypes

---

## Quick Start (After Cloning)

### 1. Build `bozopkg` & Sync GNU Packages
```bash
make bozopkg
./bozopkg/bozopkg add https://gnu.org gnu
./bozopkg/bozopkg sync
```
All GNU packages (`bash-5.3`, `binutils-2.47`, `bison-3.8`, `coreutils-9.12`, `findutils-4.11.0`, `gawk-5.4.2`, `gcc-16.2.0`, `gettext-1.0`, `glibc-2.44`, `gmp-6.3.0`, `gperf-3.3`, `grep-3.12`, `gzip-1.15`, `make-4.4`, `mpc-1.4.1`, `mpfr-4.2.2`, `mtools-4.0.50`, `nano-9.3`, `ncurses-6.6`, `sed-4.10`, `tar-1.35`, `xorriso-1.5.8`) are indexed automatically from `https://gnu.org` and cached into `bozopkg/archives/` on `bozopkg install <pkg>`.

### 2. Download Non-GNU Upstream Sources into `bozopkg/archives/`
Because non-GNU components live on separate upstream mirrors (and large source tarballs are excluded from Git), place these archives into `bozopkg/archives/` before building from scratch:

| Package | Version | Upstream Source / Mirror |
| :--- | :--- | :--- |
| **Linux Kernel** | `7.3.7` | `https://kernel.org` |
| **systemd** | `263-rc2` | `https://github.com` |
| **util-linux** | `2.42.4` | `https://kernel.org` |
| **procps-ng** | `4.0.7` | `https://gitlab.com` |
| **iproute2** | `7.3.0` | `https://kernel.org` |
| **iputils** | `20250605` | `https://github.com` |
| **dhcpcd** | `10.5.3` | `https://github.com` |
| **Plymouth** | `26.134.222` | `https://freedesktop.org` |
| **libevdev** | `1.14.0` | `https://freedesktop.org` |
| **libcap** | `2.78` | `https://kernel.org` |
| **libxcrypt** | `4.5.2` | `https://github.com` |
| **elfutils** | `0.197` | `https://sourceware.org` |
| **file** | `5.48` | `https://github.com` |
| **zlib** | `1.4` | `https://zlib.net` |
| **xz** | `5.8.5` | `https://github.com` |
| **zstd** | `1.6.0` | `https://github.com` |

### 3. Build, Audit, Boot & Package (`Makefile` Targets)
- **`make bozopkg`** — Compiles `bozopkg` for both host and `rootfs/usr/bin/bozopkg`.
- **`make kernel`** — Compiles `bzImage` (`Linux 7.3.7`) using `configs/kernel.config`.
- **`make audit`** — Runs `scripts/audit-rootfs.sh` to verify all core binaries and ELF `.so` dependencies.
- **`make qemu`** — Packs `initrd.img` from `rootfs/` and boots `bbozos GNU/Linux` in QEMU with KVM.
- **`make iso`** — Builds the bootable hybrid BIOS + UEFI ISO image (`bbozos-x86_64.iso`).

### 4. `bozopkg` CLI Reference
- `bozopkg add <url> [name]` — Add a mirror URL to `bozopkg/sources.list`
- `bozopkg sync` — Wipe old index and crawl configured mirrors for newest releases
- `bozopkg avail [query]` — List available packages with version, updated date, and mirror
- `bozopkg install <pkg>` — Build from `bozopkg/archives/`, install into `rootfs/`, and run ELF `.so` audit
- `bozopkg fix <pkg>` — Wipe broken install & `.bozo`, rebuild cleanly from `bozopkg/archives/`
- `bozopkg update <pkg>` — Purge old archive & `.bozo`, fetch new version, rebuild & install
- `bozopkg list` / `bozopkg info <pkg>` / `bozopkg verify [pkg]` / `bozopkg remove <pkg>`

### 5. Optional Console/UI Fonts (Excluded from Git)
- Drop `IosevkaTerm` `.ttf` fonts into `rootfs/usr/share/fonts/local/` before packing `initrd.img` via `make qemu` or `make iso`.

# bbozos GNU/Linux

Custom-built **x86_64 GNU/Linux** distribution built from source with **Linux**, **GNU toolchain**, **systemd**, **Plymouth**, and **`bozopkg`**.

## Release Channels
- **`main` (`stable`)** — Verified stable releases
- **`developer`** — Stable OS + full developer toolchain (`gcc`, `g++`, `make`, `bison`, headers)
- **`beta`** — Testing builds with slight uncertainties
- **`nightly`** — Experimental features and early prototypes

## `bozopkg` Commands
- `bozopkg add <url> [name]` — Register a mirror URL in `sources.list`
- `bozopkg sync` — Wipe old package index and crawl configured mirrors for newest releases
- `bozopkg avail [query]` — List available packages with version, updated date, and mirror
- `bozopkg install <pkg>` — Build from `bozopkg/archives/`, install, and run built-in ELF `.so` audit
- `bozopkg fix <pkg>` — Remove broken install & `.bozo`, rebuild cleanly from `bozopkg/archives/`
- `bozopkg update <pkg>` — Purge old archive & `.bozo`, fetch new version, rebuild & install
- `bozopkg list` / `bozopkg verify [pkg]` / `bozopkg remove <pkg>`

## External Assets (Excluded from Git)
To keep the repository lightweight, compiled binaries, source tarballs, and large font archives are excluded via `.gitignore`:
1. **Packages & Archives (`bozopkg/archives/`):** Run `bozopkg add <mirror-url>` and `bozopkg sync`, then `bozopkg install <pkg>` to download and build from source.
2. **Kernel & Initrd (`bzImage`, `initrd.img`):** Built from `configs/kernel.config` and `rootfs/` via `make iso` or `make qemu`.
3. **Optional Console/UI Fonts (`rootfs/usr/share/fonts/local/`):** Drop `IosevkaTerm` `.ttf` fonts into `rootfs/usr/share/fonts/local/` before packing `initrd.img`.

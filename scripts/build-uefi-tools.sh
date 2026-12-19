#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
source "$WORK_DIR/configs/manifest.sh"
SRC_DIR="$WORK_DIR/src"
SYSROOT="$WORK_DIR/rootfs"
JOBS="$(nproc)"

[ -x "$WORK_DIR/scripts/extract-src.sh" ] && "$WORK_DIR/scripts/extract-src.sh"

echo "=== Building bbozos GNU/Linux for x86_64 (UEFI & Installer Tools) ==="

# 1. sfdisk (util-linux-$(pkg_ver util-linux))
if [ -d "$SRC_DIR/util-linux-$(pkg_ver util-linux)" ]; then
    [ -f "$SRC_DIR/util-linux-$(pkg_ver util-linux)/Makefile" ] && make -C "$SRC_DIR/util-linux-$(pkg_ver util-linux)" distclean >/dev/null 2>&1 || true
    rm -rf "$SRC_DIR/build-sfdisk-x86_64" && mkdir -p "$SRC_DIR/build-sfdisk-x86_64"
    (cd "$SRC_DIR/build-sfdisk-x86_64" && \
        ../util-linux-$(pkg_ver util-linux)/configure --prefix=/usr --sbindir=/usr/sbin --libdir=/usr/lib \
            --disable-all-programs --enable-libfdisk --enable-libblkid --enable-libuuid --enable-libsmartcols --enable-fdisks \
            CC="gcc --sysroot=$SYSROOT" && \
        make -j"$JOBS" sfdisk && \
        cp -a .libs/libfdisk.so* .libs/libsmartcols.so* "$SYSROOT/usr/lib/" 2>/dev/null || true && \
        install -m 0755 .libs/sfdisk "$SYSROOT/usr/sbin/sfdisk" 2>/dev/null || install -m 0755 sfdisk "$SYSROOT/usr/sbin/sfdisk")
fi

# 2. dosfstools-$(pkg_ver dosfstools) (mkfs.fat / mkfs.vfat)
if [ -d "$SRC_DIR/dosfstools-$(pkg_ver dosfstools)" ]; then
    [ -f "$SRC_DIR/dosfstools-$(pkg_ver dosfstools)/Makefile" ] && make -C "$SRC_DIR/dosfstools-$(pkg_ver dosfstools)" distclean >/dev/null 2>&1 || true
    rm -rf "$SRC_DIR/build-dosfstools-x86_64" && mkdir -p "$SRC_DIR/build-dosfstools-x86_64"
    (cd "$SRC_DIR/build-dosfstools-x86_64" && \
        ../dosfstools-$(pkg_ver dosfstools)/configure --prefix=/usr --sbindir=/usr/sbin --enable-compat-symlinks \
            CC="gcc --sysroot=$SYSROOT" && \
        make -j"$JOBS" && make DESTDIR="$SYSROOT" install)
fi

# 3. e2fsprogs-$(pkg_ver e2fsprogs) (mkfs.ext4 / e2fsck)
if [ -d "$SRC_DIR/e2fsprogs-$(pkg_ver e2fsprogs)" ]; then
    [ -f "$SRC_DIR/e2fsprogs-$(pkg_ver e2fsprogs)/Makefile" ] && make -C "$SRC_DIR/e2fsprogs-$(pkg_ver e2fsprogs)" distclean >/dev/null 2>&1 || true
    rm -rf "$SRC_DIR/build-e2fsprogs-x86_64" && mkdir -p "$SRC_DIR/build-e2fsprogs-x86_64"
    (cd "$SRC_DIR/build-e2fsprogs-x86_64" && \
        ../e2fsprogs-$(pkg_ver e2fsprogs)/configure --prefix=/usr --sbindir=/usr/sbin --libdir=/usr/lib --enable-elf-shlibs \
            CC="gcc --sysroot=$SYSROOT" && \
        make -j"$JOBS" && make DESTDIR="$SYSROOT" install)
fi

# 4. pacman-contrib-$(pkg_ver pacman-contrib) (rankmirrors, paccache, pacdiff, checkupdates)
if [ -d "$SRC_DIR/pacman-contrib-$(pkg_ver pacman-contrib)" ]; then
    rm -rf "$SRC_DIR/build-pacman-contrib-x86_64"
    PKG_CONFIG_PATH="" PKG_CONFIG_SYSROOT_DIR="$SYSROOT" PKG_CONFIG_LIBDIR="$SYSROOT/usr/lib/pkgconfig:$SYSROOT/usr/share/pkgconfig" \
    meson setup "$SRC_DIR/build-pacman-contrib-x86_64" "$SRC_DIR/pacman-contrib-$(pkg_ver pacman-contrib)" \
        --cross-file "$WORK_DIR/cross/x86_64-rootfs.ini" --prefix=/usr
    ninja -C "$SRC_DIR/build-pacman-contrib-x86_64"
    DESTDIR="$SYSROOT" ninja -C "$SRC_DIR/build-pacman-contrib-x86_64" install
fi

echo "=== Finished x86_64 (UEFI & Installer Tools) ==="

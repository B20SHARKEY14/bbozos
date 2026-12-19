#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
source "$WORK_DIR/configs/manifest.sh"
SRC_DIR="$WORK_DIR/src"
MANIFEST="$WORK_DIR/configs/sources.conf"
JOBS="$(nproc)"
MODE="${1:---all}"
TARGET_ARCH="${ARCH:-x86_64}"

fetch_sources() {
    mkdir -p "$SRC_DIR"
    echo "=== Fetching & Extracting Upstream Sources into $SRC_DIR ==="
    while IFS='|' read -r name ver archive url || [ -n "$name" ]; do
        [[ -z "$name" || "$name" =~ ^# ]] && continue
        dest="$SRC_DIR/$archive"
        if [ ! -s "$dest" ]; then
            echo "  [GET]  $name ($ver) -> $archive"
            curl -fL -A "bbozos-bootstrap/1.0" --retry 3 --connect-timeout 10 -o "$dest" "$url"
        else
            echo "  [HAVE] $archive"
        fi
        tar -tf "$dest" >/dev/null
        top_dir="$((tar -tf "$dest" || true) | head -n 1 | cut -d/ -f1)"
        if [ -n "$top_dir" ] && [ ! -d "$SRC_DIR/$top_dir" ]; then
            echo "  [EXT]  $archive -> src/$top_dir"
            tar -xf "$dest" -C "$SRC_DIR"
        fi
    done < "$MANIFEST"
}

build_arch() {
    local arch="$1"
    local arch_conf="$WORK_DIR/configs/arch/${arch}.conf"
    [ -f "$arch_conf" ] || { echo "Missing $arch_conf" >&2; exit 1; }
    source "$arch_conf"

    local sysroot="$WORK_DIR/$SYSROOT"
    local cross_prefix="" cc_bin="gcc"
    if [ "$arch" != "x86_64" ]; then
        cross_prefix="${TRIPLET}-"
        cc_bin="${TRIPLET}-gcc"
    fi
    command -v "$cc_bin" >/dev/null 2>&1 || { echo "Missing $cc_bin for $arch" >&2; exit 1; }

    echo "=== Building bbozos GNU/Linux for $arch ($TRIPLET) ==="
    mkdir -p "$sysroot"/{bin,sbin,etc,proc,sys,dev,tmp,run,root,home,var} \
             "$sysroot"/usr/{bin,sbin,lib,include,share,src,local/bin,local/sbin} \
             "$sysroot"/etc/ssl/certs
    ln -sfn lib "$sysroot/usr/lib64" 2>/dev/null || true

    if [ -d "$SRC_DIR/linux-$(pkg_ver linux)" ] && { [ ! -s "$WORK_DIR/$KERNEL_OUT" ] || [ ! -f "$sysroot/usr/include/linux/version.h" ]; }; then
        [ -f "$SRC_DIR/linux-$(pkg_ver linux)/.config" ] && make -C "$SRC_DIR/linux-$(pkg_ver linux)" mrproper
        local kbuild="$SRC_DIR/build-linux-${arch}"
        mkdir -p "$kbuild"
        make -C "$SRC_DIR/linux-$(pkg_ver linux)" O="$kbuild" ARCH="$LINUX_ARCH" CROSS_COMPILE="$cross_prefix" INSTALL_HDR_PATH="$sysroot/usr" headers_install
        if [ "$arch" = "x86_64" ]; then
            cp "$WORK_DIR/configs/kernel.config" "$kbuild/.config"
            make -C "$SRC_DIR/linux-$(pkg_ver linux)" O="$kbuild" ARCH="$LINUX_ARCH" olddefconfig
        else
            make -C "$SRC_DIR/linux-$(pkg_ver linux)" O="$kbuild" ARCH="$LINUX_ARCH" CROSS_COMPILE="$cross_prefix" defconfig
        fi
        make -C "$SRC_DIR/linux-$(pkg_ver linux)" O="$kbuild" ARCH="$LINUX_ARCH" CROSS_COMPILE="$cross_prefix" -j"$JOBS" "$(basename "$KERNEL_IMAGE")"
        cp "$kbuild/$KERNEL_IMAGE" "$WORK_DIR/$KERNEL_OUT"
    fi

    if [ ! -e "$sysroot/usr/lib/libc.so" ] && [ ! -e "$sysroot/usr/lib/libc.so.6" ] && [ -d "$SRC_DIR/glibc-$(pkg_ver glibc)" ]; then
        rm -rf "$SRC_DIR/build-glibc-${arch}" && mkdir -p "$SRC_DIR/build-glibc-${arch}"
        (cd "$SRC_DIR/build-glibc-${arch}" && \
            printf 'libc_cv_forced_unwind=yes\nlibc_cv_c_cleanup=yes\n' > config.cache && \
            BUILD_CC=gcc CC="$cc_bin" CXX="${cross_prefix}g++" AR="${cross_prefix}ar" RANLIB="${cross_prefix}ranlib" \
            ../glibc-$(pkg_ver glibc)/configure --prefix=/usr --libdir=/usr/lib --host="$GLIBC_HOST" --build="$(gcc -dumpmachine)" \
                --with-headers="$sysroot/usr/include" --enable-kernel=5.4 --disable-werror --disable-multilib --cache-file=config.cache && \
            make -j"$JOBS" && make DESTDIR="$sysroot" install)
    fi

    if [ -d "$SRC_DIR/zlib-$(pkg_ver zlib)" ]; then
        rm -rf "$SRC_DIR/build-zlib-${arch}" && mkdir -p "$SRC_DIR/build-zlib-${arch}"
        (cd "$SRC_DIR/build-zlib-${arch}" && CHOST="$TRIPLET" CC="$cc_bin --sysroot=$sysroot" ../zlib-$(pkg_ver zlib)/configure --prefix=/usr --shared && make -j"$JOBS" && make DESTDIR="$sysroot" install)
    fi

    # 3b. xz (liblzma)
    if [ ! -e "$sysroot/usr/lib/liblzma.so" ] && [ -d "$SRC_DIR/xz-$(pkg_ver xz)" ]; then
        [ -f "$SRC_DIR/xz-$(pkg_ver xz)/Makefile" ] && make -C "$SRC_DIR/xz-$(pkg_ver xz)" distclean >/dev/null 2>&1 || true
        rm -rf "$SRC_DIR/build-xz-${arch}" && mkdir -p "$SRC_DIR/build-xz-${arch}"
        (cd "$SRC_DIR/build-xz-${arch}" && ../xz-$(pkg_ver xz)/configure $HOST_FLAG --prefix=/usr --libdir=/usr/lib --disable-static --disable-doc CC="$cc_bin --sysroot=$sysroot" && make -j"$JOBS" && make DESTDIR="$sysroot" install)
    fi

    # 3c. zstd (libzstd)
    if [ ! -e "$sysroot/usr/lib/libzstd.so" ] && [ -d "$SRC_DIR/zstd-$(pkg_ver zstd)" ]; then
        make -C "$SRC_DIR/zstd-$(pkg_ver zstd)" clean >/dev/null 2>&1 || true
        make -C "$SRC_DIR/zstd-$(pkg_ver zstd)/lib" -j"$JOBS" CC="$cc_bin --sysroot=$sysroot" AR="${cross_prefix}ar" PREFIX=/usr LIBDIR=/usr/lib lib-release
        make -C "$SRC_DIR/zstd-$(pkg_ver zstd)/lib" DESTDIR="$sysroot" PREFIX=/usr LIBDIR=/usr/lib install
    fi

    if [ -d "$SRC_DIR/libarchive-$(pkg_ver libarchive)" ]; then
        rm -rf "$SRC_DIR/build-libarchive-${arch}" && mkdir -p "$SRC_DIR/build-libarchive-${arch}"
        (cd "$SRC_DIR/build-libarchive-${arch}" && ac_cv_func_arc4random_buf=yes ac_cv_func_fchdir=yes ac_cv_func_fstatat=yes ac_cv_func_openat=yes ac_cv_func_futimens=yes ac_cv_func_utimensat=yes ac_cv_header_fcntl_h=yes ac_cv_func_wcslen=yes ac_cv_func_wmemcmp=yes ac_cv_func_wmemcpy=yes ac_cv_func_wmemmove=yes ac_cv_func_wmemset=yes ../libarchive-$(pkg_ver libarchive)/configure $HOST_FLAG --prefix=/usr --libdir=/usr/lib --disable-static --without-xml2 --without-expat --without-openssl --without-nettle --without-bz2lib --without-lz4 --without-lzo2 --without-iconv CC="$cc_bin --sysroot=$sysroot" CPPFLAGS="--sysroot=$sysroot -I$sysroot/usr/include" LDFLAGS="--sysroot=$sysroot -L$sysroot/usr/lib" && make -j"$JOBS" && make DESTDIR="$sysroot" install)
    fi

    if [ -d "$SRC_DIR/nettle-$(pkg_ver nettle)" ]; then
        rm -rf "$SRC_DIR/build-nettle-${arch}" && mkdir -p "$SRC_DIR/build-nettle-${arch}"
        (cd "$SRC_DIR/build-nettle-${arch}" && ../nettle-$(pkg_ver nettle)/configure $HOST_FLAG --prefix=/usr --libdir=/usr/lib --disable-static --enable-mini-gmp CC="$cc_bin --sysroot=$sysroot" CPPFLAGS="--sysroot=$sysroot -I$sysroot/usr/include" LDFLAGS="--sysroot=$sysroot -L$sysroot/usr/lib" && make -j"$JOBS" && make DESTDIR="$sysroot" install)
    fi

    if [ -d "$SRC_DIR/openssl-$(pkg_ver openssl)" ]; then
        rm -rf "$SRC_DIR/build-openssl-${arch}" && mkdir -p "$SRC_DIR/build-openssl-${arch}"
        (cd "$SRC_DIR/build-openssl-${arch}" && ../openssl-$(pkg_ver openssl)/Configure "$OPENSSL_TARGET" --prefix=/usr --openssldir=/etc/ssl --libdir=lib shared no-tests CC="$cc_bin --sysroot=$sysroot" && make -j"$JOBS" && make DESTDIR="$sysroot" install_sw install_ssldirs)
    fi

    if [ -d "$SRC_DIR/curl-$(pkg_ver curl)" ]; then
        rm -rf "$SRC_DIR/build-curl-${arch}" && mkdir -p "$SRC_DIR/build-curl-${arch}"
        (cd "$SRC_DIR/build-curl-${arch}" && PKG_CONFIG_PATH="" PKG_CONFIG_SYSROOT_DIR="$sysroot" PKG_CONFIG_LIBDIR="$sysroot/usr/lib/pkgconfig:$sysroot/usr/share/pkgconfig" ../curl-$(pkg_ver curl)/configure $HOST_FLAG --prefix=/usr --libdir=/usr/lib --disable-static --with-openssl --with-ca-bundle=/etc/ssl/certs/ca-certificates.crt --without-libpsl CC="$cc_bin --sysroot=$sysroot" CPPFLAGS="--sysroot=$sysroot -I$sysroot/usr/include" LDFLAGS="--sysroot=$sysroot -L$sysroot/usr/lib -Wl,-rpath-link,$sysroot/usr/lib" && make -j"$JOBS" && make DESTDIR="$sysroot" install)
    fi

    PAC_SRC="$(find "$SRC_DIR" -maxdepth 1 -type d -name 'pacman-*' | head -n 1)"
    if [ -n "$PAC_SRC" ]; then
        [ -f "$WORK_DIR/patches/pacman-nettle4.patch" ] && patch -d "$PAC_SRC" -N -p1 < "$WORK_DIR/patches/pacman-nettle4.patch" || true
        rm -rf "$SRC_DIR/build-pacman-${arch}"
        PKG_CONFIG_PATH="" PKG_CONFIG_SYSROOT_DIR="$sysroot" PKG_CONFIG_LIBDIR="$sysroot/usr/lib/pkgconfig:$sysroot/usr/share/pkgconfig" \
        meson setup "$SRC_DIR/build-pacman-${arch}" "$PAC_SRC" --cross-file "$WORK_DIR/$CROSS_FILE" --prefix=/usr -Dcrypto=nettle -Dcurl=enabled -Dgpgme=disabled -Ddoc=disabled -Dscriptlet-shell=/bin/bash
        ninja -C "$SRC_DIR/build-pacman-${arch}"
        DESTDIR="$sysroot" ninja -C "$SRC_DIR/build-pacman-${arch}" install
    fi

    [ ! -s "$sysroot/etc/ssl/certs/ca-certificates.crt" ] && [ -s /etc/ssl/certs/ca-certificates.crt ] && cp /etc/ssl/certs/ca-certificates.crt "$sysroot/etc/ssl/certs/ca-certificates.crt"
    echo "=== Finished $arch ($sysroot + $KERNEL_OUT) ==="
}

case "$MODE" in
    --fetch)      fetch_sources ;;
    --build)      build_arch "$TARGET_ARCH" ;;
    --all)        fetch_sources; build_arch "$TARGET_ARCH" ;;
    --all-arches) for a in x86_64 aarch64 riscv64 armv7h i686 ppc64le; do build_arch "$a"; done ;;
    *)            echo "Usage: $0 [--fetch|--build|--all|--all-arches]" >&2; exit 1 ;;
esac

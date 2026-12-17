#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${MESON_SOURCE_ROOT:-$(cd "$(dirname -- "$0")/.." && pwd)}"
SRC_DIR="$WORK_DIR/src"
SYSROOT="$WORK_DIR/rootfs"
MANIFEST="$WORK_DIR/configs/sources.conf"
JOBS="$(nproc)"
MODE="${1:---all}"

mkdir -p "$SRC_DIR" \
         "$SYSROOT"/{bin,sbin,etc,proc,sys,dev,tmp,run,root,home,var} \
         "$SYSROOT"/usr/{bin,sbin,lib,lib64,include,share,src,local/bin,local/sbin} \
         "$SYSROOT"/etc/ssl/certs

ln -sfn lib "$SYSROOT/usr/lib64" 2>/dev/null || true

fetch_sources() {
    echo "=== [1/2] Fetching & Extracting Upstream Sources into $SRC_DIR ==="
    while IFS='|' read -r name ver archive url || [ -n "$name" ]; do
        [[ -z "$name" || "$name" =~ ^# ]] && continue
        dest="$SRC_DIR/$archive"
        if [ ! -s "$dest" ]; then
            echo "  [GET]  $name ($ver) -> $archive"
            curl -fL --retry 3 --connect-timeout 10 -o "$dest" "$url"
        else
            echo "  [HAVE] $archive"
        fi
        tar -tf "$dest" >/dev/null
        top_dir="$(tar -tf "$dest" | head -n 1 | cut -d/ -f1)"
        if [ -n "$top_dir" ] && [ ! -d "$SRC_DIR/$top_dir" ]; then
            echo "  [EXT]  $archive -> src/$top_dir"
            tar -xf "$dest" -C "$SRC_DIR"
        fi
    done < "$MANIFEST"
}

build_sysroot() {
    echo "=== [2/2] Building bbozos Sysroot ($SYSROOT) & Kernel ==="

    # 1. Linux kernel headers + bzImage
    if [ -d "$SRC_DIR/linux-7.3.7" ]; then
        make -C "$SRC_DIR/linux-7.3.7" INSTALL_HDR_PATH="$SYSROOT/usr" headers_install
        cp "$WORK_DIR/configs/kernel.config" "$SRC_DIR/linux-7.3.7/.config"
        make -C "$SRC_DIR/linux-7.3.7" olddefconfig
        make -C "$SRC_DIR/linux-7.3.7" -j"$JOBS" bzImage
        cp "$SRC_DIR/linux-7.3.7/arch/x86/boot/bzImage" "$WORK_DIR/bzImage"
    fi

    # 2. TLS & Package Manager Stack (zlib -> libarchive -> nettle -> openssl -> curl -> pacman)
    if [ -d "$SRC_DIR/libarchive-3.8.11" ]; then
        mkdir -p "$SRC_DIR/build-libarchive"
        (cd "$SRC_DIR/build-libarchive" && \
            ../libarchive-3.8.11/configure --prefix=/usr --libdir=/usr/lib --disable-static \
                CC="gcc --sysroot=$SYSROOT" CPPFLAGS="--sysroot=$SYSROOT -I$SYSROOT/usr/include" LDFLAGS="--sysroot=$SYSROOT -L$SYSROOT/usr/lib" && \
            make -j"$JOBS" && make DESTDIR="$SYSROOT" install)
    fi

    if [ -d "$SRC_DIR/nettle-4.0" ]; then
        mkdir -p "$SRC_DIR/build-nettle"
        (cd "$SRC_DIR/build-nettle" && \
            ../nettle-4.0/configure --prefix=/usr --libdir=/usr/lib --disable-static \
                CC="gcc --sysroot=$SYSROOT" CPPFLAGS="--sysroot=$SYSROOT -I$SYSROOT/usr/include" LDFLAGS="--sysroot=$SYSROOT -L$SYSROOT/usr/lib" && \
            make -j"$JOBS" && make DESTDIR="$SYSROOT" install)
    fi

    if [ -d "$SRC_DIR/openssl-4.1.1" ]; then
        mkdir -p "$SRC_DIR/build-openssl"
        (cd "$SRC_DIR/build-openssl" && \
            ../openssl-4.1.1/Configure linux-x86_64 --prefix=/usr --openssldir=/etc/ssl --libdir=lib shared no-tests \
                CC="gcc --sysroot=$SYSROOT" && \
            make -j"$JOBS" && make DESTDIR="$SYSROOT" install_sw install_ssldirs)
    fi

    if [ -d "$SRC_DIR/curl-8.24.0" ]; then
        mkdir -p "$SRC_DIR/build-curl"
        (cd "$SRC_DIR/build-curl" && \
            PKG_CONFIG_PATH="" PKG_CONFIG_SYSROOT_DIR="$SYSROOT" PKG_CONFIG_LIBDIR="$SYSROOT/usr/lib/pkgconfig:$SYSROOT/usr/share/pkgconfig" \
            ../curl-8.24.0/configure --prefix=/usr --libdir=/usr/lib --disable-static --with-openssl \
                --with-ca-bundle=/etc/ssl/certs/ca-certificates.crt --without-libpsl \
                CC="gcc --sysroot=$SYSROOT" CPPFLAGS="--sysroot=$SYSROOT -I$SYSROOT/usr/include" LDFLAGS="--sysroot=$SYSROOT -L$SYSROOT/usr/lib -Wl,-rpath-link,$SYSROOT/usr/lib" && \
            make -j"$JOBS" && make DESTDIR="$SYSROOT" install)
    fi

    PAC_SRC="$(find "$SRC_DIR" -maxdepth 1 -type d -name 'pacman-*' | head -n 1)"
    if [ -n "$PAC_SRC" ]; then
        [ -f "$WORK_DIR/patches/pacman-nettle4.patch" ] && patch -d "$PAC_SRC" -N -p1 < "$WORK_DIR/patches/pacman-nettle4.patch" || true
        rm -rf "$SRC_DIR/build-pacman"
        PKG_CONFIG_PATH="" PKG_CONFIG_SYSROOT_DIR="$SYSROOT" PKG_CONFIG_LIBDIR="$SYSROOT/usr/lib/pkgconfig:$SYSROOT/usr/share/pkgconfig" \
        meson setup "$SRC_DIR/build-pacman" "$PAC_SRC" \
            --cross-file "$WORK_DIR/cross/x86_64-rootfs.ini" \
            --prefix=/usr -Dcrypto=nettle -Dcurl=enabled -Dgpgme=disabled -Ddoc=disabled -Dscriptlet-shell=/bin/bash
        ninja -C "$SRC_DIR/build-pacman"
        DESTDIR="$SYSROOT" ninja -C "$SRC_DIR/build-pacman" install
    fi

    if [ ! -s "$SYSROOT/etc/ssl/certs/ca-certificates.crt" ] && [ -s /etc/ssl/certs/ca-certificates.crt ]; then
        cp /etc/ssl/certs/ca-certificates.crt "$SYSROOT/etc/ssl/certs/ca-certificates.crt"
    fi

    ldconfig -r "$SYSROOT" 2>/dev/null || true
    echo "=== Bootstrap complete! Run: ninja -C build audit ==="
}

case "$MODE" in
    --fetch) fetch_sources ;;
    --build) build_sysroot ;;
    --all)   fetch_sources; build_sysroot ;;
    *)       echo "Usage: $0 [--fetch|--build|--all]" >&2; exit 1 ;;
esac

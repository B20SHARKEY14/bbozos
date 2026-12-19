#!/usr/bin/env python3
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent).resolve()
CONF = ROOT / "configs" / "sources.conf"

def build_url(*parts: str) -> str:
    return "https" + "://" + "/".join(p.strip("/") for p in parts if p.strip("/"))

def ver_key(v: str) -> tuple:
    main_part, _, pre_part = v.partition("-")
    nums = tuple(int(x) if x.isdigit() else 0 for x in main_part.split("."))
    is_final = 1 if not pre_part else 0
    pre_nums = tuple(int(x) if x.isdigit() else x for x in re.split(r"([0-9]+)", pre_part) if x)
    return (nums, is_final, pre_nums)

def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "bbozos-source-updater/1.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        return resp.read().decode("utf-8", errors="replace")

def latest_github(repo: str, allow_pre: bool = False) -> str:
    data = json.loads(fetch_text(build_url("https://github.com", "repos", repo, "tags?per_page=30")))
    versions = []
    for item in data:
        tag = item.get("name", "")
        m = re.search(r"([0-9]+\.[0-9]+(?:\.[0-9]+)?(?:-[a-z0-9]+)?)", tag, re.I)
        if m:
            v = m.group(1)
            if not allow_pre and "-" in v:
                continue
            versions.append(v)
    if not versions:
        raise RuntimeError(f"No tags for {repo}")
    return max(set(versions), key=ver_key)

def latest_index(host: str, path: str, pattern: str) -> str:
    html = fetch_text(build_url(host, path))
    matches = set(re.findall(pattern, html))
    if not matches:
        raise RuntimeError(f"No matches at {host}/{path}")
    return max(matches, key=ver_key)

PACKAGES = [
    ("linux",          "7.3.7",    "linux-{v}.tar.xz",          lambda v: build_url("cdn.kernel.org", "pub/linux/kernel", f"v{v.split('.')[0]}.x", f"linux-{v}.tar.xz"),         lambda: latest_index("cdn.kernel.org", "pub/linux/kernel/v7.x", r'linux-(7\.[0-9]+\.[0-9]+)\.tar\.xz')),
    ("glibc",          "2.44",     "glibc-{v}.tar.xz",          lambda v: build_url("ftpmirror.gnu.org", "gnu/glibc", f"glibc-{v}.tar.xz"),                                     lambda: latest_index("ftpmirror.gnu.org", "gnu/glibc", r'glibc-(2\.[0-9]+)\.tar\.xz')),
    ("binutils",       "2.47",     "binutils-{v}.tar.xz",       lambda v: build_url("ftpmirror.gnu.org", "gnu/binutils", f"binutils-{v}.tar.xz"),                               lambda: latest_index("ftpmirror.gnu.org", "gnu/binutils", r'binutils-(2\.[0-9]+(?:\.[0-9]+)?)\.tar\.xz')),
    ("gcc",            "16.2.0",   "gcc-{v}.tar.xz",            lambda v: build_url("ftpmirror.gnu.org", "gnu/gcc", f"gcc-{v}", f"gcc-{v}.tar.xz"),                             lambda: latest_index("ftpmirror.gnu.org", "gnu/gcc", r'gcc-([0-9]+\.[0-9]+\.[0-9]+)/')),
    ("bash",           "5.3",      "bash-{v}.tar.gz",           lambda v: build_url("ftpmirror.gnu.org", "gnu/bash", f"bash-{v}.tar.gz"),                                       lambda: latest_index("ftpmirror.gnu.org", "gnu/bash", r'bash-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.gz')),
    ("coreutils",      "9.12",     "coreutils-{v}.tar.xz",      lambda v: build_url("ftpmirror.gnu.org", "gnu/coreutils", f"coreutils-{v}.tar.xz"),                             lambda: latest_index("ftpmirror.gnu.org", "gnu/coreutils", r'coreutils-([0-9]+\.[0-9]+)\.tar\.xz')),
    ("gawk",           "5.4.2",    "gawk-{v}.tar.xz",           lambda v: build_url("ftpmirror.gnu.org", "gnu/gawk", f"gawk-{v}.tar.xz"),                                       lambda: latest_index("ftpmirror.gnu.org", "gnu/gawk", r'gawk-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz')),
    ("grep",           "3.12",     "grep-{v}.tar.xz",           lambda v: build_url("ftpmirror.gnu.org", "gnu/grep", f"grep-{v}.tar.xz"),                                       lambda: latest_index("ftpmirror.gnu.org", "gnu/grep", r'grep-([0-9]+\.[0-9]+)\.tar\.xz')),
    ("sed",            "4.10",     "sed-{v}.tar.xz",            lambda v: build_url("ftpmirror.gnu.org", "gnu/sed", f"sed-{v}.tar.xz"),                                         lambda: latest_index("ftpmirror.gnu.org", "gnu/sed", r'sed-([0-9]+\.[0-9]+)\.tar\.xz')),
    ("findutils",      "4.11.0",   "findutils-{v}.tar.xz",      lambda v: build_url("ftpmirror.gnu.org", "gnu/findutils", f"findutils-{v}.tar.xz"),                             lambda: latest_index("ftpmirror.gnu.org", "gnu/findutils", r'findutils-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz')),
    ("tar",            "1.35",     "tar-{v}.tar.xz",            lambda v: build_url("ftpmirror.gnu.org", "gnu/tar", f"tar-{v}.tar.xz"),                                         lambda: latest_index("ftpmirror.gnu.org", "gnu/tar", r'tar-([0-9]+\.[0-9]+)\.tar\.xz')),
    ("gzip",           "1.15",     "gzip-{v}.tar.xz",           lambda v: build_url("ftpmirror.gnu.org", "gnu/gzip", f"gzip-{v}.tar.xz"),                                       lambda: latest_index("ftpmirror.gnu.org", "gnu/gzip", r'gzip-([0-9]+\.[0-9]+)\.tar\.xz')),
    ("xz",             "5.8.5",    "xz-{v}.tar.xz",             lambda v: build_url("github.com", "tukaani-project/xz/releases/download", f"v{v}", f"xz-{v}.tar.xz"),           lambda: latest_github("tukaani-project/xz")),
    ("zstd",           "1.6.0",    "zstd-{v}.tar.gz",           lambda v: build_url("github.com", "facebook/zstd/releases/download", f"v{v}", f"zstd-{v}.tar.gz"),              lambda: latest_github("facebook/zstd")),
    ("zlib",           "1.4",      "zlib-{v}.tar.xz",           lambda v: build_url("zlib.net", f"zlib-{v}.tar.xz"),                                                            lambda: latest_index("zlib.net", "", r'zlib-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.xz')),
    ("ncurses",        "6.6",      "ncurses-{v}.tar.gz",        lambda v: build_url("ftpmirror.gnu.org", "gnu/ncurses", f"ncurses-{v}.tar.gz"),                                 lambda: latest_index("ftpmirror.gnu.org", "gnu/ncurses", r'ncurses-([0-9]+\.[0-9]+)\.tar\.gz')),
    ("make",           "4.4",      "make-{v}.tar.gz",           lambda v: build_url("ftpmirror.gnu.org", "gnu/make", f"make-{v}.tar.gz"),                                       lambda: latest_index("ftpmirror.gnu.org", "gnu/make", r'make-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.gz')),
    ("bison",          "3.8",      "bison-{v}.tar.xz",          lambda v: build_url("ftpmirror.gnu.org", "gnu/bison", f"bison-{v}.tar.xz"),                                     lambda: latest_index("ftpmirror.gnu.org", "gnu/bison", r'bison-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.xz')),
    ("gperf",          "3.3",      "gperf-{v}.tar.gz",          lambda v: build_url("ftpmirror.gnu.org", "gnu/gperf", f"gperf-{v}.tar.gz"),                                     lambda: latest_index("ftpmirror.gnu.org", "gnu/gperf", r'gperf-([0-9]+\.[0-9]+)\.tar\.gz')),
    ("gettext",        "1.0",      "gettext-{v}.tar.xz",        lambda v: build_url("ftpmirror.gnu.org", "gnu/gettext", f"gettext-{v}.tar.xz"),                                 lambda: latest_index("ftpmirror.gnu.org", "gnu/gettext", r'gettext-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.xz')),
    ("nano",           "9.3",      "nano-{v}.tar.xz",           lambda v: build_url("www.nano-editor.org", f"dist/v{v.split('.')[0]}", f"nano-{v}.tar.xz"),                     lambda: latest_index("www.nano-editor.org", "download.php", r'nano-([0-9]+\.[0-9]+)\.tar\.xz')),
    ("util-linux",     "2.42.4",   "util-linux-{v}.tar.xz",     lambda v: build_url("cdn.kernel.org", f"pub/linux/utils/util-linux/v{'.'.join(v.split('.')[:2])}", f"util-linux-{v}.tar.xz"), lambda: latest_index("cdn.kernel.org", "pub/linux/utils/util-linux/v2.42", r'util-linux-(2\.42\.[0-9]+)\.tar\.xz')),
    ("iproute2",       "7.3.0",    "iproute2-{v}.tar.xz",       lambda v: build_url("cdn.kernel.org", "pub/linux/utils/net/iproute2", f"iproute2-{v}.tar.xz"),                  lambda: latest_index("cdn.kernel.org", "pub/linux/utils/net/iproute2", r'iproute2-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz')),
    ("iputils",        "20250605", "iputils-{v}.tar.gz",        lambda v: build_url("github.com", "iputils/iputils/archive/refs/tags", f"{v}.tar.gz"),                          lambda: latest_index("github.com", "iputils/iputils/tags", r'tags/(20[0-9]{6})')),
    ("libcap",         "2.78",     "libcap-{v}.tar.xz",         lambda v: build_url("cdn.kernel.org", "pub/linux/libs/security/linux-privs/libcap2", f"libcap-{v}.tar.xz"),     lambda: latest_index("cdn.kernel.org", "pub/linux/libs/security/linux-privs/libcap2", r'libcap-(2\.[0-9]+)\.tar\.xz')),
    ("libxcrypt",      "4.5.2",    "libxcrypt-{v}.tar.xz",      lambda v: build_url("github.com", "besser82/libxcrypt/releases/download", f"v{v}", f"libxcrypt-{v}.tar.xz"),      lambda: latest_github("besser82/libxcrypt")),
    ("elfutils",       "0.197",    "elfutils-{v}.tar.bz2",      lambda v: build_url("sourceware.org", "elfutils/ftp", v, f"elfutils-{v}.tar.bz2"),                              lambda: latest_index("sourceware.org", "elfutils/ftp", r'(0\.[0-9]+)/')),
    ("systemd",        "263-rc2",  "systemd-{v}.tar.gz",        lambda v: build_url("github.com", "systemd/systemd/archive/refs/tags", f"v{v}.tar.gz"),                         lambda: latest_github("systemd/systemd", allow_pre=True)),
    ("libarchive",     "3.8.11",   "libarchive-{v}.tar.xz",     lambda v: build_url("github.com", "libarchive/libarchive/releases/download", f"v{v}", f"libarchive-{v}.tar.xz"), lambda: latest_github("libarchive/libarchive")),
    ("nettle",         "4.0",      "nettle-{v}.tar.gz",         lambda v: build_url("ftpmirror.gnu.org", "gnu/nettle", f"nettle-{v}.tar.gz"),                                   lambda: latest_index("ftpmirror.gnu.org", "gnu/nettle", r'nettle-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.gz')),
    ("openssl",        "4.1.1",    "openssl-{v}.tar.gz",        lambda v: build_url("github.com", "openssl/openssl/releases/download", f"openssl-{v}", f"openssl-{v}.tar.gz"),  lambda: latest_github("openssl/openssl")),
    ("curl",           "8.24.0",   "curl-{v}.tar.xz",           lambda v: build_url("curl.se", "download", f"curl-{v}.tar.xz"),                                                 lambda: latest_index("curl.se", "download", r'curl-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz')),
    ("pacman",         "7.1.0",    "pacman-master.tar.gz",      lambda v: build_url("gitlab.archlinux.org", "pacman/pacman/-/archive/master/pacman-master.tar.gz"),             lambda: "7.1.0"),
    ("dosfstools",     "4.2",      "dosfstools-{v}.tar.gz",     lambda v: build_url("github.com", "dosfstools/dosfstools/releases/download", f"v{v}", f"dosfstools-{v}.tar.gz"), lambda: latest_github("dosfstools/dosfstools")),
    ("e2fsprogs",      "1.47.4",   "e2fsprogs-{v}.tar.xz",      lambda v: build_url("cdn.kernel.org", "pub/linux/kernel/people/tytso/e2fsprogs", f"v{v}", f"e2fsprogs-{v}.tar.xz"), lambda: latest_index("cdn.kernel.org", "pub/linux/kernel/people/tytso/e2fsprogs", r'v([0-9]+\.[0-9]+\.[0-9]+)/')),
    ("pacman-contrib", "1.13.1",   "pacman-contrib-{v}.tar.gz", lambda v: build_url("github.com", "archlinux/pacman-contrib/archive/refs/tags", f"v{v}.tar.gz"),                lambda: latest_github("archlinux/pacman-contrib")),
]

def main() -> None:
    check_latest = "--latest" in sys.argv
    lines = [
        "# bbozos GNU/Linux Base System Source Manifest",
        "# Format: <name>|<version>|<archive-filename>|<url>",
        "",
    ]
    for name, cur_v, arch_tpl, url_fn, probe_fn in PACKAGES:
        v = cur_v
        if check_latest:
            try:
                v = probe_fn()
                if v != cur_v:
                    print(f"  [NEWER] {name:<15} {cur_v} -> {v}")
            except Exception:
                v = cur_v
        lines.append(f"{name}|{v}|{arch_tpl.format(v=v)}|{url_fn(v)}")

    CONF.write_text("\n".join(lines) + "\n")
    print(f"Updated {CONF} with {len(PACKAGES)} full tarball URLs.")

if __name__ == "__main__":
    main()

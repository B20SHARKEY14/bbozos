#!/usr/bin/env python3
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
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
    with urllib.request.urlopen(req, timeout=4) as resp:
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

PROBES = {
    "linux":          lambda: latest_index("cdn.kernel.org", "pub/linux/kernel/v7.x", r'linux-(7\.[0-9]+\.[0-9]+)\.tar\.xz'),
    "glibc":          lambda: latest_index("ftpmirror.gnu.org", "gnu/glibc", r'glibc-(2\.[0-9]+)\.tar\.xz'),
    "binutils":       lambda: latest_index("ftpmirror.gnu.org", "gnu/binutils", r'binutils-(2\.[0-9]+(?:\.[0-9]+)?)\.tar\.xz'),
    "gcc":            lambda: latest_index("ftpmirror.gnu.org", "gnu/gcc", r'gcc-([0-9]+\.[0-9]+\.[0-9]+)/'),
    "bash":           lambda: latest_index("ftpmirror.gnu.org", "gnu/bash", r'bash-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.gz'),
    "coreutils":      lambda: latest_index("ftpmirror.gnu.org", "gnu/coreutils", r'coreutils-([0-9]+\.[0-9]+)\.tar\.xz'),
    "gawk":           lambda: latest_index("ftpmirror.gnu.org", "gnu/gawk", r'gawk-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz'),
    "grep":           lambda: latest_index("ftpmirror.gnu.org", "gnu/grep", r'grep-([0-9]+\.[0-9]+)\.tar\.xz'),
    "sed":            lambda: latest_index("ftpmirror.gnu.org", "gnu/sed", r'sed-([0-9]+\.[0-9]+)\.tar\.xz'),
    "findutils":      lambda: latest_index("ftpmirror.gnu.org", "gnu/findutils", r'findutils-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz'),
    "tar":            lambda: latest_index("ftpmirror.gnu.org", "gnu/tar", r'tar-([0-9]+\.[0-9]+)\.tar\.xz'),
    "gzip":           lambda: latest_index("ftpmirror.gnu.org", "gnu/gzip", r'gzip-([0-9]+\.[0-9]+)\.tar\.xz'),
    "xz":             lambda: latest_github("tukaani-project/xz"),
    "zstd":           lambda: latest_github("facebook/zstd"),
    "zlib":           lambda: latest_github("madler/zlib"),
    "ncurses":        lambda: latest_index("ftpmirror.gnu.org", "gnu/ncurses", r'ncurses-([0-9]+\.[0-9]+)\.tar\.gz'),
    "make":           lambda: latest_index("ftpmirror.gnu.org", "gnu/make", r'make-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.gz'),
    "bison":          lambda: latest_index("ftpmirror.gnu.org", "gnu/bison", r'bison-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.xz'),
    "gperf":          lambda: latest_index("ftpmirror.gnu.org", "gnu/gperf", r'gperf-([0-9]+\.[0-9]+)\.tar\.gz'),
    "gettext":        lambda: latest_index("ftpmirror.gnu.org", "gnu/gettext", r'gettext-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.xz'),
    "nano":           lambda: latest_index("www.nano-editor.org", "download.php", r'nano-([0-9]+\.[0-9]+)\.tar\.xz'),
    "util-linux":     lambda: latest_index("cdn.kernel.org", "pub/linux/utils/util-linux/v2.42", r'util-linux-(2\.42\.[0-9]+)\.tar\.xz'),
    "iproute2":       lambda: latest_index("cdn.kernel.org", "pub/linux/utils/net/iproute2", r'iproute2-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz'),
    "iputils":        lambda: latest_index("github.com", "iputils/iputils/tags", r'tags/(20[0-9]{6})'),
    "libcap":         lambda: latest_index("cdn.kernel.org", "pub/linux/libs/security/linux-privs/libcap2", r'libcap-(2\.[0-9]+)\.tar\.xz'),
    "libxcrypt":      lambda: latest_github("besser82/libxcrypt"),
    "elfutils":       lambda: latest_index("sourceware.org", "elfutils/ftp", r'(0\.[0-9]+)/'),
    "systemd":        lambda: latest_github("systemd/systemd", allow_pre=True),
    "libarchive":     lambda: latest_github("libarchive/libarchive"),
    "nettle":         lambda: latest_index("ftpmirror.gnu.org", "gnu/nettle", r'nettle-([0-9]+\.[0-9]+(?:\.[0-9]+)?)\.tar\.gz'),
    "openssl":        lambda: latest_github("openssl/openssl"),
    "curl":           lambda: latest_index("curl.se", "download", r'curl-([0-9]+\.[0-9]+\.[0-9]+)\.tar\.xz'),
    "dosfstools":     lambda: latest_github("dosfstools/dosfstools"),
    "e2fsprogs":      lambda: latest_index("cdn.kernel.org", "pub/linux/kernel/people/tytso/e2fsprogs", r'v([0-9]+\.[0-9]+\.[0-9]+)/'),
    "pacman-contrib": lambda: latest_github("archlinux/pacman-contrib"),
}

def main() -> None:
    check_latest = "--latest" in sys.argv
    raw_lines = CONF.read_text().splitlines()
    entries: list[tuple[int, str, str, str, str]] = []

    for idx, raw in enumerate(raw_lines):
        line = raw.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        parts = line.split("|")
        if len(parts) >= 4:
            entries.append((idx, parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip()))

    results: dict[str, str] = {}
    if check_latest:
        probe_items = [(name, cur_v) for _, name, cur_v, _, _ in entries if name in PROBES]
        total = len(probe_items)
        done = 0
        with ThreadPoolExecutor(max_workers=12) as pool:
            fut_map = {pool.submit(PROBES[name]): (name, cur_v) for name, cur_v in probe_items}
            for fut in as_completed(fut_map):
                name, cur_v = fut_map[fut]
                done += 1
                sys.stderr.write(f"\r  Checking upstream versions: {done}/{total} ({name})...   ")
                sys.stderr.flush()
                try:
                    cand = fut.result()
                    results[name] = cand if ver_key(cand) > ver_key(cur_v) else cur_v
                except Exception:
                    results[name] = cur_v
        sys.stderr.write("\r" + " " * 60 + "\r")
        sys.stderr.flush()

    updated = 0
    for idx, name, cur_v, archive, url in entries:
        new_v = results.get(name, cur_v)
        if new_v != cur_v:
            print(f"  [NEWER] {name:<15} {cur_v} -> {new_v}")
            archive = archive.replace(cur_v, new_v)
            url = url.replace(cur_v, new_v)
            updated += 1
        raw_lines[idx] = f"{name}|{new_v}|{archive}|{url}"

    CONF.write_text("\n".join(raw_lines) + "\n")
    print(f"Manifest {CONF} checked ({updated} package(s) updated).")

if __name__ == "__main__":
    main()

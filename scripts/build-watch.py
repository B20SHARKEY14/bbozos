#!/usr/bin/env python3
import os
import re
import shutil
import sys
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent).resolve()
LOG_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ROOT / "build" / "build-all-arches.log"

STAGE_GLOSSARY = {
    "CC":        "Target C Compiler (gcc -> .o)",
    "CXX":       "Target C++ Compiler (g++ -> .o)",
    "AS":        "Assembler (as -> .o)",
    "AR":        "Static Archiver (ar -> .a)",
    "RANLIB":    "Static Archive Symbol Indexer",
    "LD":        "Linker (ld -> binary / vmlinux)",
    "CCLD":      "Libtool C Linker (.la / .so)",
    "CXXLD":     "Libtool C++ Linker (.la / .so)",
    "HOSTCC":    "Host C Compiler (build-machine tool)",
    "HOSTCXX":   "Host C++ Compiler (build-machine tool)",
    "HOSTLD":    "Host Linker (build-machine tool)",
    "HOSTRUSTC": "Host Rust Compiler (build-machine tool)",
    "RUSTC":     "Target Rust Compiler (rustc -> .o/.rlib)",
    "CARGO":     "Rust Cargo Package Builder",
    "BINDGEN":   "Rust C-Header FFI Binding Generator",
    "HDRINST":   "Kernel UAPI Header Install",
    "INSTALL":   "Installing files into sysroot",
    "GEN":       "Generating source / header file",
    "YACC":      "Bison parser generator",
    "LEX":       "Flex lexer generator",
    "GPERF":     "GNU gperf perfect hash generator",
    "PERL":      "Perl code/asm generator (OpenSSL/kernel)",
    "PYTHON":    "Python generator script",
    "MSGFMT":    "Gettext locale (.mo) compiler",
    "SYSHDR":    "Kernel syscall UAPI header generator",
    "SYSTBL":    "Kernel syscall dispatch table generator",
    "VDSO":      "Kernel virtual DSO (vDSO) builder",
    "OBJTOOL":   "Kernel stack-validation & orc unwinder",
    "MODPOST":   "Kernel module symbol post-processor",
    "BTF":       "BPF Type Format debug info generator",
    "DTC":       "Device Tree Blob (.dtb) compiler",
    "STRIP":     "Stripping debug symbols",
    "OBJCOPY":   "Extracting raw kernel image",
    "MKIMAGE":   "U-Boot kernel image wrapper",
    "UIMAGE":    "U-Boot uImage kernel builder",
    "GZIP":      "Compressing image (gzip)",
    "XZ":        "Compressing image (xz)",
    "ZSTD":      "Compressing image (zstd)",
    "LZ4":       "Compressing image (lz4)",
    "LZMA":      "Compressing image (lzma)",
    "BZIP2":     "Compressing image (bzip2)",
}

OP_RE = re.compile(r"^\s*(" + "|".join(STAGE_GLOSSARY.keys()) + r")\s+(.+)$")
GCC_SRC_RE = re.compile(r"\b(?:[a-z0-9_-]+-)?(gcc|g\+\+|ar|ranlib)\b.*?\s([^\s]+\.(?:c|cc|cpp|S|s|o|a))\b")
ANSI_RE = re.compile(r"\033\[[0-9;]*m")

ORDERED_ARCHS = ["x86_64", "aarch64", "riscv64", "armv7h", "i686", "ppc64le"]
PREFERRED_PKGS = ["linux", "glibc", "zlib", "xz", "zstd", "libarchive", "nettle", "openssl", "curl", "pacman"]

LIB_PREFIXES = {
    "glibc":      ("libc.so",),
    "zlib":       ("libz.so",),
    "xz":         ("liblzma.so",),
    "zstd":       ("libzstd.so",),
    "libarchive": ("libarchive.so",),
    "nettle":     ("libnettle.so",),
    "openssl":    ("libssl.so",),
    "curl":       ("libcurl.so",),
}

@lru_cache(maxsize=1)
def load_archs() -> tuple[dict[str, str], ...]:
    arch_dir = ROOT / "configs/arch"
    found: dict[str, dict[str, str]] = {}
    for conf in sorted(arch_dir.glob("*.conf")):
        data: dict[str, str] = {}
        for line in conf.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip()
        if "ARCH" in data:
            found[data["ARCH"]] = data
    ordered = [found[a] for a in ORDERED_ARCHS if a in found]
    for a, d in found.items():
        if a not in ORDERED_ARCHS:
            ordered.append(d)
    return tuple(ordered)

def discover_packages(archs: tuple[dict[str, str], ...]) -> list[str]:
    discovered: set[str] = set(PREFERRED_PKGS)
    src_dir = ROOT / "src"
    if src_dir.is_dir():
        suffixes = tuple(f"-{a['ARCH']}" for a in archs)
        with os.scandir(src_dir) as it:
            for entry in it:
                if entry.is_dir() and entry.name.startswith("build-"):
                    stem = entry.name[6:]
                    for suf in suffixes:
                        if stem.endswith(suf):
                            discovered.add(stem[: -len(suf)])
                            break
    result = [p for p in PREFERRED_PKGS if p in discovered]
    for p in sorted(discovered):
        if p not in result:
            result.append(p)
    return result

def has_lib(sr: Path, prefixes: tuple[str, ...]) -> bool:
    for sub in ("usr/lib", "usr/lib64", "lib"):
        ldir = sr / sub
        if ldir.is_dir():
            try:
                with os.scandir(ldir) as it:
                    for entry in it:
                        if entry.name.startswith(prefixes):
                            return True
            except OSError:
                pass
    return False

def count_objects_fast(bdir: Path) -> int:
    if not bdir.is_dir():
        return 0
    total = 0
    stack = [bdir]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(Path(entry.path))
                    elif entry.name.endswith((".o", ".lo")):
                        total += 1
        except OSError:
            pass
    return total

def pkg_status(arch_cfg: dict[str, str], pkg: str) -> tuple[str, bool]:
    sr = ROOT / arch_cfg["SYSROOT"]
    arch = arch_cfg["ARCH"]

    done = False
    if pkg == "linux":
        kp = ROOT / arch_cfg["KERNEL_OUT"]
        done = kp.is_file() and kp.stat().st_size > 0
    elif pkg == "pacman":
        done = (sr / "usr/bin/pacman").is_file()
    elif pkg in LIB_PREFIXES:
        done = has_lib(sr, LIB_PREFIXES[pkg])

    if done:
        return "\033[1;32mOK\033[0m", True

    bdir = ROOT / "src" / f"build-{pkg}-{arch}"
    objs = count_objects_fast(bdir)
    if objs > 0:
        return f"\033[1;33m{objs}o\033[0m", False
    if bdir.is_dir():
        return "\033[36mcfg\033[0m", False
    return "\033[2m..\033[0m", False

def scan_tail(path: Path, archs: tuple[dict[str, str], ...]) -> tuple[str, str, str]:
    cur_arch = "detecting..."
    cur_op = "RUNNING"
    cur_target = "compiling..."
    if not path.exists():
        return cur_arch, "IDLE", "waiting for build log..."

    with path.open("rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - 65536), os.SEEK_SET)
        chunk = f.read().decode("utf-8", errors="replace")

    for raw in chunk.splitlines():
        line = raw.strip()
        if line.startswith("=== Building bbozos GNU/Linux for "):
            cur_arch = line.split("for ", 1)[1].split(" ", 1)[0]
        elif line.startswith("=== Finished "):
            cur_arch = f"{line.split('Finished ', 1)[1].split(' ', 1)[0]} (done)"

        m = OP_RE.match(raw)
        if m:
            cur_op, cur_target = m.group(1), m.group(2).strip()
            continue

        gm = GCC_SRC_RE.search(line)
        if gm:
            tool, src_file = gm.groups()
            cur_op = "CXX" if tool == "g++" else ("AR" if tool in ("ar", "ranlib") else "CC")
            sp = Path(src_file)
            if not sp.is_absolute() and cur_arch and " (" not in cur_arch:
                for bdir in sorted((ROOT / "src").glob(f"build-*-{cur_arch}")):
                    cand = (bdir / sp).resolve()
                    if cand.exists():
                        sp = cand
                        break
            try:
                cur_target = "/" + str(sp.resolve().relative_to(ROOT))
            except Exception:
                cur_target = "/" + src_file.lstrip("./")
        elif "Configure" in line or "configure:" in line:
            cur_op, cur_target = "CONFIG", line
        elif "meson setup" in line:
            cur_op, cur_target = "MESON", line
        elif line.startswith("[") and "/" in line and "]" in line:
            cur_op, cur_target = "NINJA", line

    if cur_arch == "detecting...":
        for a in archs:
            if not (ROOT / a["SYSROOT"] / "usr/bin/pacman").is_file():
                cur_arch = a["ARCH"]
                break

    return cur_arch, cur_op, cur_target

def clip(text: str, max_len: int) -> str:
    if max_len <= 3:
        return text[:max(0, max_len)]
    return text if len(text) <= max_len else text[: max_len - 3] + "..."

def make_progress_bar(done: int, total: int, cols: int) -> str:
    pct = int((done * 100) / total) if total else 100
    label = f" {done}/{total} ({pct}%)"
    inner_w = max(10, cols - len(label) - 6)
    filled = int((done * inner_w) / total) if total else inner_w
    empty = inner_w - filled
    return f"  [\033[1;32m{'█' * filled}\033[2m{'░' * empty}\033[0m]{label}"

def render_once() -> bool:
    cols = max(60, shutil.get_terminal_size((100, 24)).columns)
    archs = load_archs()
    pkgs = discover_packages(archs)
    cur_arch, cur_op, cur_target = scan_tail(LOG_PATH, archs)
    op_desc = STAGE_GLOSSARY.get(cur_op, cur_op)
    log_mb = f"{LOG_PATH.stat().st_size / (1024*1024):.1f} MiB" if LOG_PATH.exists() else "0 MiB"

    arch_col = 11
    avail = max(len(pkgs) * 5, cols - arch_col)
    col_w = max(5, avail // len(pkgs))
    hdr_chars = max(3, col_w - 1)

    bar = "=" * cols
    dash = "-" * cols

    lines = [
        bar,
        clip("bbozos GNU/Linux Recursive Multi-Arch Build Monitor (Ctrl+C to exit)", cols).center(cols),
        bar,
        f"  Active Target : \033[1;36m{cur_arch}\033[0m  (Log size: {log_mb})",
        clip(f"  Current Stage : {cur_op:<9} ({op_desc})", cols).replace(
            f"{cur_op:<9}", f"\033[1;33m{cur_op:<9}\033[0m", 1
        ),
        f"  Current File  : {clip(cur_target, max(10, cols - 18))}",
        dash,
        "  ARCH     " + "".join(f"{p.upper()[:hdr_chars]:<{col_w}}" for p in pkgs),
        dash,
    ]

    done_count = 0
    total_count = len(archs) * len(pkgs)

    for a in archs:
        row_cells = []
        for p in pkgs:
            label, done = pkg_status(a, p)
            if done:
                done_count += 1
            vis = ANSI_RE.sub("", label)
            if len(vis) >= col_w:
                label = vis[: max(2, col_w - 1)]
                vis = label
            pad = " " * max(1, col_w - len(vis))
            row_cells.append(label + pad)
        lines.append(f"  {a['ARCH']:<9}" + "".join(row_cells))

    lines.append(dash)
    lines.append(make_progress_bar(done_count, total_count, cols))
    lines.append(bar)

    out = "\n".join(lines) + "\n"
    if sys.stdout.isatty():
        sys.stdout.write("\033[H\033[2J" + out)
    else:
        sys.stdout.write(out)
    sys.stdout.flush()
    return done_count == total_count

def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

def main() -> None:
    watch_pid = None
    if "--pid" in sys.argv:
        idx = sys.argv.index("--pid")
        if idx + 1 < len(sys.argv):
            watch_pid = int(sys.argv[idx + 1])

    if "--once" in sys.argv or not sys.stdout.isatty():
        render_once()
        return
    try:
        while True:
            done = render_once()
            if watch_pid is not None and not pid_alive(watch_pid):
                render_once()
                break
            if watch_pid is None and done:
                print("\033[1;32m[ALL ARCHITECTURES & PACKAGES COMPLETE!]\033[0m")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopped build monitor.")

if __name__ == "__main__":
    main()

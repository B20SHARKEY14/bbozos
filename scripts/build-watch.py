#!/usr/bin/env python3
import os
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent)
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

ORDERED_ARCHS = ["x86_64", "aarch64", "riscv64", "armv7h", "i686", "ppc64le"]

def load_archs() -> list[dict[str, str]]:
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
    return ordered

def discover_packages(archs: list[dict[str, str]]) -> list[str]:
    preferred = ["linux", "glibc", "zlib", "xz", "zstd", "libarchive", "nettle", "openssl", "curl", "pacman"]
    discovered: set[str] = set(preferred)
    src_dir = ROOT / "src"
    if src_dir.is_dir():
        for bdir in src_dir.glob("build-*"):
            if not bdir.is_dir():
                continue
            name = bdir.name[len("build-"):]
            for a in archs:
                suffix = f"-{a['ARCH']}"
                if name.endswith(suffix):
                    discovered.add(name[: -len(suffix)])
                    break
    result = [p for p in preferred if p in discovered]
    for p in sorted(discovered):
        if p not in result:
            result.append(p)
    return result

def count_objects(bdir: Path) -> int:
    if not bdir.is_dir():
        return 0
    total = 0
    for _, _, files in os.walk(bdir):
        for fn in files:
            if fn.endswith((".o", ".lo")):
                total += 1
    return total

def pkg_status(arch_cfg: dict[str, str], pkg: str) -> tuple[str, bool]:
    sr = ROOT / arch_cfg["SYSROOT"]
    arch = arch_cfg["ARCH"]
    bdir = ROOT / "src" / f"build-{pkg}-{arch}"

    checks: dict[str, bool] = {
        "linux":      (ROOT / arch_cfg["KERNEL_OUT"]).is_file() and (ROOT / arch_cfg["KERNEL_OUT"]).stat().st_size > 0,
        "glibc":      (sr / "usr/lib/libc.so").exists() or (sr / "usr/lib/libc.so.6").exists(),
        "zlib":       any(sr.rglob("libz.so*")),
        "xz":         any(sr.rglob("liblzma.so*")),
        "zstd":       any(sr.rglob("libzstd.so*")),
        "libarchive": any(sr.rglob("libarchive.so*")),
        "nettle":     any(sr.rglob("libnettle.so*")),
        "openssl":    any(sr.rglob("libssl.so*")),
        "curl":       any(sr.rglob("libcurl.so*")),
        "pacman":     (sr / "usr/bin/pacman").is_file(),
    }

    if checks.get(pkg, False):
        return "\033[1;32mOK\033[0m", True

    objs = count_objects(bdir)
    if objs > 0:
        return f"\033[1;33m{objs}o\033[0m", False
    if bdir.is_dir():
        return "\033[36mcfg\033[0m", False
    return "\033[2m..\033[0m", False

def scan_tail(path: Path, archs: list[dict[str, str]]) -> tuple[str, str, str]:
    cur_arch = "detecting..."
    cur_op = "RUNNING"
    cur_target = "compiling..."
    if not path.exists():
        return cur_arch, "IDLE", "waiting for build log..."

    with path.open("rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - 131072), os.SEEK_SET)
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
                # Resolve relative to src/build-<pkg>-<arch> if present
                for bdir in sorted((ROOT / "src").glob(f"build-*-{cur_arch}")):
                    cand = (bdir / sp).resolve()
                    if cand.exists():
                        sp = cand
                        break
            try:
                cur_target = "/" + str(sp.resolve().relative_to(ROOT.resolve()))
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

    all_done = True
    for a in archs:
        row_cells = []
        for p in pkgs:
            label, done = pkg_status(a, p)
            if not done:
                all_done = False
            vis = re.sub(r"\033\[[0-9;]*m", "", label)
            if len(vis) >= col_w:
                label = vis[: max(2, col_w - 1)]
                vis = label
            pad = " " * max(1, col_w - len(vis))
            row_cells.append(label + pad)
        lines.append(f"  {a['ARCH']:<9}" + "".join(row_cells))

    lines.append(bar)

    is_tty = sys.stdout.isatty()
    if is_tty:
        sys.stdout.write("\033[H\033[J" + "\n".join(lines) + "\n")
    else:
        sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()
    return all_done

def main() -> None:
    if "--once" in sys.argv or not sys.stdout.isatty():
        render_once()
        return
    try:
        while True:
            if render_once():
                print("\033[1;32m[ALL ARCHITECTURES & PACKAGES COMPLETE!]\033[0m")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopped build monitor.")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent).resolve()
DEFAULT_LOG = ROOT / "build" / "build-all-arches.log"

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
CORE_PKGS = ["linux", "glibc", "zlib", "xz", "zstd", "libarchive", "nettle", "openssl", "curl", "pacman"]
UEFI_PKGS = ["systemd-efi", "sfdisk", "dosfstools", "e2fsprogs", "pacman-contrib"]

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

def select_scope(cmd: list[str] | None, log_path: Path) -> tuple[list[dict[str, str]], list[str], str]:
    all_archs = list(load_archs())
    cmd_str = " ".join(cmd or [])
    head_line = ""
    if log_path.exists():
        try:
            with log_path.open("r", encoding="utf-8", errors="replace") as f:
                head_line = f.readline().strip()
        except OSError:
            pass

    if ("build-uefi-tools" in cmd_str or "build-uefi" in cmd_str) or "UEFI & Installer Tools" in head_line:
        x86 = [a for a in all_archs if a["ARCH"] == "x86_64"]
        return x86, list(UEFI_PKGS), "UEFI & Installer Tools"

    if "--build" in cmd_str:
        target = os.environ.get("ARCH", "")
        for tok in (cmd or []):
            if tok.startswith("ARCH="):
                target = tok.split("=", 1)[1]
        if target:
            filtered = [a for a in all_archs if a["ARCH"] == target]
            if filtered:
                return filtered, list(CORE_PKGS), f"Single-Arch ({target})"

    if "kernel" in cmd_str:
        x86 = [a for a in all_archs if a["ARCH"] == "x86_64"]
        return x86, ["linux"], "Kernel Build (x86_64)"

    return all_archs, list(CORE_PKGS), "Multi-Arch Full Matrix"

def is_fresh(path: Path, min_mtime: float) -> bool:
    try:
        st = path.stat()
        return st.st_size > 0 and st.st_mtime >= min_mtime
    except OSError:
        return False

def has_lib(sr: Path, prefixes: tuple[str, ...], min_mtime: float = 0.0) -> bool:
    for sub in ("usr/lib", "usr/lib64", "lib"):
        ldir = sr / sub
        if ldir.is_dir():
            try:
                with os.scandir(ldir) as it:
                    for entry in it:
                        if entry.name.startswith(prefixes):
                            if is_fresh(Path(entry.path), min_mtime):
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

def pkg_tar_mtime(pkg: str) -> float:
    for f in (ROOT / "src").glob(f"{pkg}-*.tar.*"):
        try:
            return f.stat().st_mtime - 5.0
        except OSError:
            pass
    return 0.0

def pkg_status(arch_cfg: dict[str, str], pkg: str) -> tuple[str, bool]:
    sr = ROOT / arch_cfg["SYSROOT"]
    arch = arch_cfg["ARCH"]
    min_mtime = pkg_tar_mtime(pkg)

    done = False
    if pkg == "linux":
        done = is_fresh(ROOT / arch_cfg["KERNEL_OUT"], min_mtime)
    elif pkg == "pacman":
        done = is_fresh(sr / "usr/bin/pacman", min_mtime)
    elif pkg == "systemd-efi":
        done = is_fresh(sr / "usr/lib/systemd/boot/efi/systemd-bootx64.efi", min_mtime)
    elif pkg == "sfdisk":
        done = is_fresh(sr / "usr/sbin/sfdisk", min_mtime)
    elif pkg == "dosfstools":
        done = is_fresh(sr / "usr/sbin/mkfs.fat", min_mtime)
    elif pkg == "e2fsprogs":
        done = is_fresh(sr / "usr/sbin/mkfs.ext4", min_mtime)
    elif pkg == "pacman-contrib":
        done = is_fresh(sr / "usr/bin/rankmirrors", min_mtime)
    elif pkg in LIB_PREFIXES:
        done = has_lib(sr, LIB_PREFIXES[pkg], min_mtime)

    if done:
        return "\033[1;32mOK\033[0m", True

    bdir = ROOT / "src" / f"build-{pkg}-{arch}"
    if not bdir.is_dir() and pkg == "systemd-efi":
        bdir = ROOT / "src" / "build-systemd-efi"
    objs = count_objects_fast(bdir)
    if objs > 0:
        return f"\033[1;33m{objs}o\033[0m", False
    if bdir.is_dir():
        return "\033[36mcfg\033[0m", False
    return "\033[2m..\033[0m", False

def normalize_target_path(raw_target: str, cur_arch: str) -> str:
    tok = raw_target.strip().split()[0] if raw_target.strip() else ""
    if not tok:
        return raw_target
    sp = Path(tok)
    if not sp.is_absolute() and cur_arch and " (" not in cur_arch and cur_arch != "detecting...":
        for bdir in sorted((ROOT / "src").glob(f"build-*-{cur_arch}")):
            cand = (bdir / sp).resolve()
            if cand.exists():
                sp = cand
                break
        else:
            kdir = ROOT / "src" / f"build-linux-{cur_arch}"
            if kdir.is_dir() and "/" in tok:
                sp = (kdir / sp).resolve()
    try:
        return "/" + str(sp.resolve().relative_to(ROOT))
    except Exception:
        return "/" + tok.lstrip("./")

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
            cur_op = m.group(1)
            cur_target = normalize_target_path(m.group(2), cur_arch)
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

    if cur_arch == "detecting...":
        for a in archs:
            kp = ROOT / a["KERNEL_OUT"]
            pac = ROOT / a["SYSROOT"] / "usr/bin/pacman"
            if not (kp.is_file() and kp.stat().st_size > 0 and pac.is_file()):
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

def render_once(log_path: Path, cmd: list[str] | None = None) -> bool:
    cols = max(60, shutil.get_terminal_size((100, 24)).columns)
    archs, pkgs, mode_label = select_scope(cmd, log_path)
    cur_arch, cur_op, cur_target = scan_tail(log_path, archs)
    op_desc = STAGE_GLOSSARY.get(cur_op, cur_op)
    log_mb = f"{log_path.stat().st_size / (1024*1024):.1f} MiB" if log_path.exists() else "0 MiB"

    arch_col = 11
    avail = max(len(pkgs) * 4, cols - arch_col)
    col_w = max(4, avail // len(pkgs))
    hdr_chars = max(3, col_w - 1)

    bar = "=" * cols
    dash = "-" * cols

    lines = [
        bar,
        clip("bbozos GNU/Linux Recursive Multi-Arch Build Monitor (Ctrl+C to exit)", cols).center(cols),
        bar,
        f"  Build Mode    : \033[1;35m{mode_label}\033[0m",
        f"  Active Target : \033[1;36m{cur_arch}\033[0m  (Log size: {log_mb})",
        clip(f"  Current Stage : {cur_op:<9} ({op_desc})", cols).replace(
            f"{cur_op:<9}", f"\033[1;33m{cur_op:<9}\033[0m", 1
        ),
        f"  Current File  : {clip(cur_target, max(10, cols - 18))}",
        dash,
        "  ARCH     " + "".join(f"{p.upper()[:hdr_chars]:<{col_w}}" for p in pkgs),
        dash,
    ]

    min_mtime = max((f.stat().st_mtime for f in (ROOT / 'src').glob('*.tar.*')), default=0.0) - 5.0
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

def run_watched(cmd: list[str], log_path: Path) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("wb") as lf:
        proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)

        def forward_sig(signum: int, _frame: object) -> None:
            if proc.poll() is None:
                try:
                    os.killpg(os.getpgid(proc.pid), signum)
                except ProcessLookupError:
                    pass

        signal.signal(signal.SIGINT, forward_sig)
        signal.signal(signal.SIGTERM, forward_sig)

        try:
            while proc.poll() is None:
                if sys.stdout.isatty():
                    render_once(log_path, cmd)
                time.sleep(0.5)
        except KeyboardInterrupt:
            if proc.poll() is None:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                except ProcessLookupError:
                    pass
            proc.wait()
            print("\nStopped build monitor.")
            return 130

        if sys.stdout.isatty():
            render_once(log_path)

    summary = ROOT / "scripts" / "build-summary.py"
    if summary.is_file():
        subprocess.run([sys.executable, str(summary), str(log_path)], check=False)
    return proc.returncode or 0

def main() -> None:
    if "--run" in sys.argv:
        idx = sys.argv.index("--run")
        cmd = sys.argv[idx + 1 :]
        if not cmd:
            sys.exit("Usage: build-watch.py --run <command...>")
        sys.exit(run_watched(cmd, DEFAULT_LOG))

    log_path = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else DEFAULT_LOG
    if "--once" in sys.argv or not sys.stdout.isatty():
        render_once(log_path)
        return
    try:
        while True:
            if render_once(log_path):
                print("\033[1;32m[ALL ARCHITECTURES & PACKAGES COMPLETE!]\033[0m")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopped build monitor.")

if __name__ == "__main__":
    main()

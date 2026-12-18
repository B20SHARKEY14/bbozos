#!/usr/bin/env python3
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent)
LOG_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "build-all-arches.log"

ARCHS = [
    ("x86_64",  "rootfs",         "bzImage"),
    ("aarch64", "rootfs-aarch64", "Image-aarch64.gz"),
    ("riscv64", "rootfs-riscv64", "Image-riscv64.gz"),
    ("armv7h",  "rootfs-armv7h",  "zImage-armv7h"),
    ("i686",    "rootfs-i686",    "bzImage-i686"),
    ("ppc64le", "rootfs-ppc64le", "zImage-ppc64le"),
]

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

def scan_log(path: Path) -> tuple[str, str, str, int, int]:
    cur_arch = "starting..."
    cur_op = "IDLE"
    cur_target = "waiting for output..."
    errs = 0
    warns = 0
    if not path.exists():
        return cur_arch, cur_op, cur_target, errs, warns

    for raw in path.read_text(errors="replace").splitlines():
        line = raw.strip()
        if line.startswith("=== Building bbozos GNU/Linux for "):
            cur_arch = line.split("for ", 1)[1].split(" ", 1)[0]
        elif line.startswith("=== Finished "):
            cur_arch = f"{line.split('Finished ', 1)[1].split(' ', 1)[0]} (done)"
        elif ": error:" in line or ": fatal error:" in line or "*** [" in line:
            errs += 1
        elif ": warning:" in line:
            warns += 1

        m = OP_RE.match(raw)
        if m:
            cur_op, cur_target = m.group(1), m.group(2).strip()
        elif "Configure" in line or "configure:" in line:
            cur_op, cur_target = "CONFIG", line[:68]
        elif "meson setup" in line:
            cur_op, cur_target = "MESON", line[:68]
        elif line.startswith("[") and "/" in line and "]" in line:
            cur_op, cur_target = "NINJA", line[:68]

    return cur_arch, cur_op, cur_target, errs, warns

def render_once() -> bool:
    cur_arch, cur_op, cur_target, errs, warns = scan_log(LOG_PATH)
    op_desc = STAGE_GLOSSARY.get(cur_op, cur_op)

    sys.stdout.write("\033[H\033[2J")
    print("==================================================================")
    print("  bbozos GNU/Linux Live Multi-Arch Build Monitor (Ctrl+C to exit)")
    print("==================================================================")
    print(f"  Active Target : \033[1;36m{cur_arch}\033[0m")
    print(f"  Current Stage : \033[1;33m{cur_op:<8}\033[0m ({op_desc})")
    print(f"  Current File  : {cur_target[:60]}")
    print(f"  Diagnostics   : \033[1;31m{errs} errors\033[0m | \033[1;33m{warns} warnings\033[0m")
    print("------------------------------------------------------------------")
    print("  ARCH      KERNEL           GLIBC     OPENSSL   CURL      PACMAN")
    print("------------------------------------------------------------------")

    all_done = True
    for arch, sysroot_rel, kout in ARCHS:
        sr = ROOT / sysroot_rel
        k_ok = "\033[1;32mOK\033[0m" if (ROOT / kout).is_file() and (ROOT / kout).stat().st_size > 0 else "\033[2m..\033[0m"
        g_ok = "\033[1;32mOK\033[0m" if ((sr / "usr/lib/libc.so").exists() or (sr / "usr/lib/libc.so.6").exists()) else "\033[2m..\033[0m"
        o_ok = "\033[1;32mOK\033[0m" if (sr / "usr/bin/openssl").is_file() else "\033[2m..\033[0m"
        c_ok = "\033[1;32mOK\033[0m" if (sr / "usr/bin/curl").is_file() else "\033[2m..\033[0m"
        p_ok = "\033[1;32mOK\033[0m" if (sr / "usr/bin/pacman").is_file() else "\033[2m..\033[0m"
        if not (sr / "usr/bin/pacman").is_file():
            all_done = False
        print(f"  {arch:<9} {k_ok:<16} {g_ok:<18} {o_ok:<18} {c_ok:<18} {p_ok}")

    print("==================================================================")
    sys.stdout.flush()
    return all_done

def main() -> None:
    if "--once" in sys.argv:
        render_once()
        return
    try:
        while True:
            done = render_once()
            if done:
                print("\033[1;32m[ALL 6 ARCHITECTURES COMPLETE!]\033[0m")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopped build monitor.")

if __name__ == "__main__":
    main()

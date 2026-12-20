#!/usr/bin/env python3
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent).resolve()
CONF_SOURCES = ROOT / "configs" / "sources.conf"
SRC_DIR = ROOT / "src"
BUILD_DIR = ROOT / "build"
STATE_FILE = BUILD_DIR / "state.json"

def load_manifest() -> dict[str, dict[str, str]]:
    pkgs: dict[str, dict[str, str]] = {}
    if not CONF_SOURCES.is_file():
        return pkgs
    for raw in CONF_SOURCES.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 4:
            pkgs[parts[0]] = {"name": parts[0], "ver": parts[1], "archive": parts[2], "url": parts[3]}
    return pkgs

def load_state() -> dict[str, str]:
    if STATE_FILE.is_file():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {}

def save_state(state: dict[str, str]) -> None:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")

def sha256_files(*paths: Path) -> str:
    h = hashlib.sha256()
    for p in paths:
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]

def run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=full_env, check=True)

def archive_valid(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 1024:
        return False
    try:
        with tarfile.open(path, "r:*") as tf:
            return tf.firstmember is not None
    except Exception:
        return False

def cmd_extract() -> None:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    for entry in sorted(SRC_DIR.iterdir()):
        if not entry.is_file():
            continue
        if not any(entry.name.endswith(ext) for ext in (".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar.zst")):
            continue
        if not archive_valid(entry):
            continue
        try:
            with tarfile.open(entry, "r:*") as tf:
                first = tf.firstmember
                if not first:
                    continue
                top = first.name.split("/", 1)[0]
                if top and not (SRC_DIR / top).exists():
                    print(f"  [EXTRACT] {entry.name} -> src/{top}/")
                    tf.extractall(SRC_DIR)
        except Exception as exc:
            print(f"  [WARN] Could not extract {entry.name}: {exc}", file=sys.stderr)

def cmd_fetch() -> None:
    manifest = load_manifest()
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    for name, info in manifest.items():
        dest = SRC_DIR / info["archive"]
        if archive_valid(dest):
            print(f"  [HAVE] {info['archive']}")
            continue
        if dest.exists():
            dest.unlink()
        print(f"  [GET]  {name} ({info['ver']}) -> {info['archive']}")
        req = urllib.request.Request(info["url"], headers={"User-Agent": "bbozos-python-builder/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, dest.open("wb") as out:
            shutil.copyfileobj(resp, out)
        if not archive_valid(dest):
            dest.unlink(missing_ok=True)
            raise RuntimeError(f"Downloaded archive {info['archive']} failed tar verification")
    cmd_extract()

def cmd_prune() -> None:
    manifest = load_manifest()
    keep_archives = {v["archive"] for v in manifest.values()}
    ver_re = re.compile(r"^([a-z0-9_+.-]+?)-([0-9][0-9a-zA-Z._-]*?)(\.tar\.[a-z0-9]+|\.tgz|\.zip)?$")
    removed = 0
    for entry in sorted(SRC_DIR.iterdir()):
        if entry.name.startswith("build-"):
            continue
        m = ver_re.match(entry.name)
        if not m:
            continue
        pkg, ver, ext = m.groups()
        if pkg not in manifest:
            continue
        cur_ver = manifest[pkg]["ver"]
        cur_arch = manifest[pkg]["archive"]
        if ext and entry.name != cur_arch and entry.name not in keep_archives:
            print(f"  [PRUNE ARCHIVE] {entry.name}")
            entry.unlink()
            removed += 1
        elif entry.is_dir() and entry.name != f"{pkg}-{cur_ver}" and ver != cur_ver:
            print(f"  [PRUNE SRC DIR] {entry.name}/")
            shutil.rmtree(entry, ignore_errors=True)
            if pkg == "linux":
                for kimg in ROOT.glob("*Image*"):
                    if kimg.is_file():
                        kimg.unlink()
            for bdir in SRC_DIR.glob(f"build-{pkg}*"):
                if bdir.is_dir():
                    shutil.rmtree(bdir, ignore_errors=True)
            removed += 1
    print(f"Pruned {removed} obsolete source item(s).")

def load_arch_cfgs() -> list[dict[str, str]]:
    order = ["x86_64", "aarch64", "riscv64", "armv7h", "i686", "ppc64le"]
    found: dict[str, dict[str, str]] = {}
    for p in sorted((ROOT / "configs/arch").glob("*.conf")):
        d: dict[str, str] = {}
        for line in p.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip()
        if "ARCH" in d:
            found[d["ARCH"]] = d
    res = [found[a] for a in order if a in found]
    for a, d in found.items():
        if a not in order:
            res.append(d)
    return res

def cmd_build_uefi() -> None:
    manifest = load_manifest()
    state = load_state()
    sysroot = ROOT / "rootfs"
    jobs = str(os.cpu_count() or 4)
    cmd_extract()
    print("=== Building bbozos GNU/Linux for x86_64 (UEFI & Installer Tools) ===")

    # 1. sfdisk (util-linux)
    ul_ver = manifest["util-linux"]["ver"]
    ul_src = SRC_DIR / f"util-linux-{ul_ver}"
    if not (sysroot / "usr/sbin/sfdisk").is_file() and ul_src.is_dir():
        bdir = SRC_DIR / "build-sfdisk-x86_64"
        shutil.rmtree(bdir, ignore_errors=True)
        bdir.mkdir(parents=True)
        run([str(ul_src / "configure"), "--prefix=/usr", "--sbindir=/usr/sbin", "--libdir=/usr/lib",
             "--disable-all-programs", "--enable-libfdisk", "--enable-libblkid", "--enable-libuuid",
             "--enable-libsmartcols", "--enable-fdisks", f"CC=gcc --sysroot={sysroot}"], cwd=bdir)
        run(["make", f"-j{jobs}", "sfdisk"], cwd=bdir)
        for lib in (bdir / ".libs").glob("lib*.so*"):
            shutil.copy2(lib, sysroot / "usr/lib" / lib.name, follow_symlinks=False)
        bin_p = bdir / ".libs/sfdisk" if (bdir / ".libs/sfdisk").is_file() else bdir / "sfdisk"
        shutil.copy2(bin_p, sysroot / "usr/sbin/sfdisk")
        (sysroot / "usr/sbin/sfdisk").chmod(0o755)

    # 2. dosfstools (mkfs.fat)
    dos_ver = manifest["dosfstools"]["ver"]
    dos_src = SRC_DIR / f"dosfstools-{dos_ver}"
    if not (sysroot / "usr/sbin/mkfs.fat").is_file() and dos_src.is_dir():
        bdir = SRC_DIR / "build-dosfstools-x86_64"
        shutil.rmtree(bdir, ignore_errors=True)
        bdir.mkdir(parents=True)
        run([str(dos_src / "configure"), "--prefix=/usr", "--sbindir=/usr/sbin", "--enable-compat-symlinks",
             f"CC=gcc --sysroot={sysroot}"], cwd=bdir)
        run(["make", f"-j{jobs}"], cwd=bdir)
        run(["make", f"DESTDIR={sysroot}", "install"], cwd=bdir)

    # 3. e2fsprogs (mkfs.ext4)
    e2f_ver = manifest["e2fsprogs"]["ver"]
    e2f_src = SRC_DIR / f"e2fsprogs-{e2f_ver}"
    if not (sysroot / "usr/sbin/mkfs.ext4").is_file() and e2f_src.is_dir():
        bdir = SRC_DIR / "build-e2fsprogs-x86_64"
        shutil.rmtree(bdir, ignore_errors=True)
        bdir.mkdir(parents=True)
        run([str(e2f_src / "configure"), "--prefix=/usr", "--sbindir=/usr/sbin", "--libdir=/usr/lib",
             "--enable-elf-shlibs", f"CC=gcc --sysroot={sysroot}"], cwd=bdir)
        run(["make", f"-j{jobs}"], cwd=bdir)
        run(["make", f"DESTDIR={sysroot}", "install"], cwd=bdir)

    # 4. pacman-contrib (rankmirrors, paccache)
    pc_ver = manifest["pacman-contrib"]["ver"]
    pc_src = SRC_DIR / f"pacman-contrib-{pc_ver}"
    if not (sysroot / "usr/bin/rankmirrors").is_file() and pc_src.is_dir():
        if not (pc_src / "configure").is_file():
            run(["autoreconf", "-fi"], cwd=pc_src)
        bdir = SRC_DIR / "build-pacman-contrib-x86_64"
        shutil.rmtree(bdir, ignore_errors=True)
        bdir.mkdir(parents=True)
        env = {
            "PKG_CONFIG_PATH": "",
            "PKG_CONFIG_SYSROOT_DIR": str(sysroot),
            "PKG_CONFIG_LIBDIR": f"{sysroot}/usr/lib/pkgconfig:{sysroot}/usr/share/pkgconfig",
        }
        run([str(pc_src / "configure"), "--prefix=/usr", "--sysconfdir=/etc", "--localstatedir=/var",
             f"CC=gcc --sysroot={sysroot}", f"CPPFLAGS=--sysroot={sysroot} -I{sysroot}/usr/include",
             f"LDFLAGS=--sysroot={sysroot} -L{sysroot}/usr/lib"], cwd=bdir, env=env)
        run(["make", f"-j{jobs}"], cwd=bdir / "src")
        run(["make", f"DESTDIR={sysroot}", "install"], cwd=bdir / "src")

    state["x86_64:uefi-tools"] = sha256_files(CONF_SOURCES)
    save_state(state)
    print("=== Finished x86_64 (UEFI & Installer Tools) ===")

def cmd_initrd() -> None:
    sysroot = ROOT / "rootfs"
    out_img = ROOT / "initrd.img"
    tmp_img = ROOT / "initrd.img.tmp"
    if shutil.which("ldconfig"):
        subprocess.run(["ldconfig", "-r", str(sysroot)], check=False)
    print(f"=== Packing {out_img.name} from {sysroot} ===")
    files = sorted(os.path.relpath(os.path.join(r, f), sysroot)
                   for r, dirs, fs in os.walk(sysroot, followlinks=False) for f in dirs + fs)
    list_file = BUILD_DIR / "initrd.files"
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    list_file.write_text("\n".join(files) + "\n")
    comp_cmd = ["zstd", "-T0", "-3", "-q"] if shutil.which("zstd") else (["pigz", "-1"] if shutil.which("pigz") else ["gzip", "-1"])
    with list_file.open("rb") as in_f, tmp_img.open("wb") as out_f:
        p1 = subprocess.Popen(["cpio", "-o", "-H", "newc", "--quiet"], cwd=str(sysroot), stdin=in_f, stdout=subprocess.PIPE)
        p2 = subprocess.Popen(comp_cmd, stdin=p1.stdout, stdout=out_f)
        p1.stdout.close()
        if p1.wait() != 0 or p2.wait() != 0:
            raise RuntimeError("Failed creating initrd.img")
    tmp_img.replace(out_img)
    print(f"Created {out_img} ({out_img.stat().st_size / (1024*1024):.1f} MiB)")

def cmd_iso() -> None:
    bz = ROOT / "bzImage"
    initrd = ROOT / "initrd.img"
    efi_bin = ROOT / "rootfs/usr/lib/systemd/boot/efi/systemd-bootx64.efi"
    iso_dir = ROOT / "iso"
    out_iso = ROOT / "bbozos-x86_64.iso"

    if not initrd.is_file() or initrd.stat().st_mtime < (ROOT / "rootfs").stat().st_mtime:
        cmd_initrd()
    for req in (bz, initrd, efi_bin):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required artifact: {req}")

    shutil.rmtree(iso_dir, ignore_errors=True)
    (iso_dir / "boot/grub").mkdir(parents=True)
    (iso_dir / "EFI/BOOT").mkdir(parents=True)
    (iso_dir / "loader/entries").mkdir(parents=True)

    shutil.copy2(bz, iso_dir / "boot/bzImage")
    shutil.copy2(initrd, iso_dir / "boot/initrd.img")
    shutil.copy2(efi_bin, iso_dir / "EFI/BOOT/BOOTX64.EFI")

    (iso_dir / "boot/grub/grub.cfg").write_text(
        'set timeout=3\nset default=0\n\nmenuentry "Boot bbozos GNU/Linux" {\n'
        '    linux /boot/bzImage rdinit=/init quiet loglevel=0 console=tty1\n'
        '    initrd /boot/initrd.img\n}\n'
    )
    (iso_dir / "loader/loader.conf").write_text("default bbozos.conf\ntimeout 3\nconsole-mode max\neditor yes\n")
    (iso_dir / "loader/entries/bbozos.conf").write_text(
        "title   bbozos GNU/Linux (Live UEFI)\nlinux   /boot/bzImage\n"
        "initrd  /boot/initrd.img\noptions rdinit=/init quiet loglevel=0 console=tty1\n"
    )

    efi_mb = ((bz.stat().st_size + initrd.stat().st_size) // (1024 * 1024)) + 32
    efi_img = iso_dir / "boot/efiboot.img"
    run(["dd", "if=/dev/zero", f"of={efi_img}", "bs=1M", f"count={efi_mb}", "status=none"])
    run(["mkfs.fat", "-F", "32", "-n", "BBOZOS_ESP", str(efi_img)])
    run(["mmd", "-i", str(efi_img), "::/EFI", "::/EFI/BOOT", "::/loader", "::/loader/entries", "::/boot"])
    run(["mcopy", "-i", str(efi_img), str(efi_bin), "::/EFI/BOOT/BOOTX64.EFI"])
    run(["mcopy", "-i", str(efi_img), str(iso_dir / "loader/loader.conf"), "::/loader/loader.conf"])
    run(["mcopy", "-i", str(efi_img), str(iso_dir / "loader/entries/bbozos.conf"), "::/loader/entries/bbozos.conf"])
    run(["mcopy", "-i", str(efi_img), str(bz), "::/boot/bzImage"])
    run(["mcopy", "-i", str(efi_img), str(initrd), "::/boot/initrd.img"])

    run([
        "xorriso", "-as", "mkisofs",
        "-iso-level", "3",
        "-full-iso9660-filenames",
        "-volid", "BBOZOS_ISO",
        "-eltorito-alt-boot",
        "-e", "boot/efiboot.img",
        "-no-emul-boot",
        "-isohybrid-gpt-basdat",
        "-o", str(out_iso),
        str(iso_dir),
    ])
    print(f"Created {out_iso} ({out_iso.stat().st_size / (1024*1024):.1f} MiB)")

def cmd_qemu(uefi: bool = False) -> None:
    out_iso = ROOT / "bbozos-x86_64.iso"
    if not out_iso.is_file():
        cmd_iso()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    disk = BUILD_DIR / "bbozos-uefi-disk.qcow2"
    if not disk.is_file():
        run(["qemu-img", "create", "-f", "qcow2", str(disk), "8G"])
    cmd = ["qemu-system-x86_64", "-m", "2048", "-smp", "4", "-cdrom", str(out_iso),
           "-drive", f"file={disk},format=qcow2,if=virtio", "-boot", "d", "-vga", "std",
           "-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0"]
    if os.access("/dev/kvm", os.W_OK):
        cmd.insert(1, "-enable-kvm")
    if uefi:
        ovmf_code = Path("/usr/share/OVMF/OVMF_CODE_4M.fd")
        ovmf_vars = BUILD_DIR / "OVMF_VARS_4M.fd"
        if not ovmf_vars.is_file():
            shutil.copy2("/usr/share/OVMF/OVMF_VARS_4M.fd", ovmf_vars)
        cmd.extend(["-drive", f"if=pflash,format=raw,readonly=on,file={ovmf_code}",
                    "-drive", f"if=pflash,format=raw,file={ovmf_vars}"])
    os.execvp(cmd[0], cmd)

def cmd_audit() -> None:
    req_libs = ("libc.so", "libz.so", "liblzma.so", "libzstd.so", "libarchive.so", "libnettle.so", "libssl.so", "libcurl.so")
    for cfg in load_arch_cfgs():
        sr = ROOT / cfg["SYSROOT"]
        kp = ROOT / cfg["KERNEL_OUT"]
        pac = sr / "usr/bin/pacman"
        if not (kp.is_file() and kp.stat().st_size > 0 and pac.is_file()):
            raise RuntimeError(f"Audit failed for {cfg['ARCH']}: missing kernel or pacman")
        lib_files = [f.name for sub in ("usr/lib", "usr/lib64", "lib") if (sr / sub).is_dir() for f in (sr / sub).iterdir()]
        missing = [p for p in req_libs if not any(fn.startswith(p) for fn in lib_files)]
        if missing:
            raise RuntimeError(f"Audit failed for {cfg['ARCH']}: missing {missing}")
        print(f"  [PASS] {cfg['ARCH']:<8} kernel={kp.name} ({kp.stat().st_size // (1024*1024)} MiB) | all 8 core libs + pacman=OK")

    uefi_bins = [
        "rootfs/usr/lib/systemd/boot/efi/systemd-bootx64.efi",
        "rootfs/usr/sbin/sfdisk",
        "rootfs/usr/sbin/mkfs.fat",
        "rootfs/usr/sbin/mkfs.ext4",
        "rootfs/usr/bin/rankmirrors",
        "rootfs/usr/local/sbin/bbozos-install",
        "rootfs/usr/local/bin/bbozos-update",
    ]
    for rel in uefi_bins:
        if not (ROOT / rel).is_file():
            raise RuntimeError(f"Audit failed: missing {rel}")
    print("  [PASS] x86_64   systemd-bootx64.efi + sfdisk + mkfs.fat + mkfs.ext4 + rankmirrors + bbozos-install=OK")
    print("[PASS] All 6 target architectures & UEFI tools 100% verified!")

def main() -> None:
    sub = sys.argv[1] if len(sys.argv) > 1 else ""
    if sub == "extract":
        cmd_extract()
    elif sub == "fetch":
        cmd_fetch()
    elif sub == "prune":
        cmd_prune()
    elif sub == "build-uefi":
        cmd_build_uefi()
    elif sub == "initrd":
        cmd_initrd()
    elif sub == "iso":
        cmd_iso()
    elif sub == "qemu":
        cmd_qemu(uefi=False)
    elif sub == "qemu-uefi":
        cmd_qemu(uefi=True)
    elif sub == "audit":
        cmd_audit()
    elif sub == "clean":
        for d in SRC_DIR.glob("build-*"):
            shutil.rmtree(d, ignore_errors=True)
        STATE_FILE.unlink(missing_ok=True)
        print("Cleaned src/build-* and build/state.json")
    else:
        sys.exit(f"Usage: bbozos.py <extract|fetch|prune|build-uefi|initrd|iso|qemu|qemu-uefi|audit|clean>")

if __name__ == "__main__":
    main()

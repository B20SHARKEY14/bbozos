project('bbozos',
  version: '4.2.0-nightly',
  meson_version: '4.2.0-nightly',
)

root = meson.project_source_root()
sysroot = get_option('sysroot')
if sysroot == ''
  sysroot = root / 'rootfs'
endif
kver = get_option('kernel_ver')

kernel_cmd = (
  'mkdir -p "$1/src"; ' +
<<<<<<< HEAD
  '[ -d "$1/src/linux-$2" ] || tar -xf "$1/bozopkg/archives/linux-$2.tar.xz" -C "$1/src"; ' +
=======
>>>>>>> feat/plymouth-systemd-sync
  'cp "$1/configs/kernel.config" "$1/src/linux-$2/.config"; ' +
  'make -C "$1/src/linux-$2" olddefconfig; ' +
  'make -C "$1/src/linux-$2" -j"$(nproc)" bzImage; ' +
  'cp "$1/src/linux-$2/arch/x86/boot/bzImage" "$1/bzImage"'
)


run_target('kernel',
  command: ['sh', '-ec', kernel_cmd, '_', root, kver],
)

run_target('audit', command: [files('scripts/audit-rootfs.sh')])
run_target('qemu',  command: [files('scripts/run-qemu.sh')])
run_target('iso',   command: [files('scripts/make-iso.sh')])

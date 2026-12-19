project('bbozos',
  version: '4.3.0-nightly',
  meson_version: '>= 1.3.0',
)

root = meson.project_source_root()
arch = get_option('arch')
sysroot = get_option('sysroot')
if sysroot == ''
  sysroot = arch == 'x86_64' ? (root / 'rootfs') : (root / ('rootfs-' + arch))
endif
kver = get_option('kernel_ver')

kernel_cmd = (
  'mkdir -p "$1/src"; ' +
  'cp "$1/configs/kernel.config" "$1/src/linux-$2/.config"; ' +
  'make -C "$1/src/linux-$2" olddefconfig; ' +
  'make -C "$1/src/linux-$2" -j"$(nproc)" bzImage; ' +
  'cp "$1/src/linux-$2/arch/x86/boot/bzImage" "$1/bzImage"'
)

run_target('fetch',            command: [files('scripts/bootstrap.sh'), '--fetch'])
run_target('bootstrap',        command: [files('scripts/bootstrap.sh'), '--all'])
run_target('build-arch',       command: [files('scripts/build-watch.py'), '--run', 'env', 'ARCH=' + arch, files('scripts/bootstrap.sh'), '--build'])
run_target('build-all-arches', command: [files('scripts/build-watch.py'), '--run', files('scripts/bootstrap.sh'), '--all-arches'])
run_target('build-summary',    command: [files('scripts/build-summary.py')])
run_target('watch',            command: [files('scripts/build-watch.py')])
run_target('kernel',           command: ['sh', '-ec', kernel_cmd, '_', root, kver])
run_target('audit',            command: [files('scripts/audit-rootfs.sh')])
run_target('audit-all',        command: [files('scripts/audit-all-arches.sh')])
run_target('clean-builds',     command: ['sh', '-c', 'rm -rf "$1"/src/build-* && echo "Cleaned src/build-*"', '_', root])
run_target('qemu',             command: [files('scripts/run-qemu.sh')])
run_target('iso',              command: [files('scripts/make-iso.sh')])
run_target('readme',           command: [files('scripts/update-readme.py')])
run_target('bump-patch',       command: [files('scripts/release.sh'), 'bump-patch'])
run_target('promote-beta',     command: [files('scripts/release.sh'), 'promote-beta'])
run_target('promote-stable',   command: [files('scripts/release.sh'), 'promote-stable'])
run_target('build-uefi-tools', command: [files('scripts/build-watch.py'), '--run', files('scripts/build-uefi-tools.sh')])
run_target('sync-branches',    command: [files('scripts/sync-branches.sh')])
run_target('check-sources',    command: [files('scripts/check-sources.sh')])
run_target('update-sources',   command: [files('scripts/update-sources.py'), '--latest'])
run_target('qemu-uefi',        command: [files('scripts/run-qemu-uefi.sh')])
run_target('update',           command: [files('scripts/update-system.sh'), 'all'])
run_target('update-x86_64',    command: [files('scripts/update-system.sh'), 'x86_64'])

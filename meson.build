project('bbozos',
  version: '4.3.0-nightly',
  meson_version: '>= 1.3.0',
)

root = meson.project_source_root()
py = find_program('python3')
bbozos_py = files('scripts/bbozos.py')
watch_py = files('scripts/build-watch.py')

run_command(py, bbozos_py, 'extract', check: true)

arch = get_option('arch')

run_target('fetch',            command: [py, bbozos_py, 'fetch'])
run_target('extract-src',      command: [py, bbozos_py, 'extract'])
run_target('update-sources',   command: [py, files('scripts/update-sources.py'), '--latest'])
run_target('prune-sources',    command: [py, bbozos_py, 'prune'])
run_target('build-arch',       command: [py, watch_py, '--run', 'env', 'ARCH=' + arch, files('scripts/bootstrap.sh'), '--build'])
run_target('build-all-arches', command: [py, watch_py, '--run', files('scripts/bootstrap.sh'), '--all-arches'])
run_target('build-uefi-tools', command: [py, watch_py, '--run', py, bbozos_py, 'build-uefi'])
run_target('initrd',           command: [py, bbozos_py, 'initrd'])
run_target('iso',              command: [py, bbozos_py, 'iso'])
run_target('qemu',             command: [py, bbozos_py, 'qemu'])
run_target('qemu-uefi',        command: [py, bbozos_py, 'qemu-uefi'])
run_target('audit',            command: [py, bbozos_py, 'audit'])
run_target('audit-all',        command: [py, bbozos_py, 'audit'])
run_target('clean-builds',     command: [py, bbozos_py, 'clean'])
run_target('build-summary',    command: [py, files('scripts/build-summary.py')])
run_target('watch',            command: [py, watch_py])
run_target('readme',           command: [py, files('scripts/update-readme.py')])
run_target('sync-branches',    command: [files('scripts/sync-branches.sh')])
run_target('bump-patch',       command: [files('scripts/release.sh'), 'bump-patch'])
run_target('promote-beta',     command: [files('scripts/release.sh'), 'promote-beta'])
run_target('promote-stable',   command: [files('scripts/release.sh'), 'promote-stable'])

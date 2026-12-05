# bbozos GNU/Linux Git & Commit Rules

## 1. Branch Naming
- `feature/<name>` — New packages, services, or subsystems (e.g. `feature/core-cli`)
- `fix/<name>` — Bug fixes or boot/build repairs (e.g. `fix/fstab-mount`)
- `chore/<name>` — Build scripts, `.gitignore`, or documentation

## 2. Commit Message Format
`<type>(<scope>): <imperative summary under 72 chars>`

Allowed types:
- `feat`  — New package installed to `rootfs` or new OS capability
- `fix`   — Bug fix or boot/service repair
- `boot`  — Kernel, `/init`, `systemd`, or Plymouth changes
- `chore` — Build scripts (`run-qemu.sh`, `make-iso.sh`), `.gitignore`, docs

Examples:
- `feat(ncurses): install ncurses-6.6 and widec compatibility symlinks`
- `feat(procps): install procps-ng for ps, top, and free`
- `boot(plymouth): enable bbozos-bar splash under systemd`
- `chore(qemu): bump initrd tmpfs limit to 5G`

## 3. Merge (MR) Workflow
1. Branch off `main` (`git checkout -b feature/<name>`).
2. Commit one package or logical change at a time.
3. Verify boot in QEMU (`./run-qemu.sh` -> `0 loaded units listed.`).
4. Merge back to `main` using `git merge --no-ff <branch>` so MR history is preserved in `gitk`.
5. Tag working milestones on `main` (`git tag -a v0.x-<name> -m "..."`).

## 4. Direct Actions Allowed on `main`
- Quick read-only audits (`rootfs` / `src` checks, `gitk` inspection).
- Building and test-booting the ISO / initrd (`./run-qemu.sh`, `./make-iso.sh`).
- Minor script/chore tweaks (`chore(qemu): ...`) that do not alter installed `rootfs` packages.

## 5. Build Channels (`nightly` -> `developer` -> `beta` -> `main` [stable])
- `nightly`   — Bleeding-edge experiments and daily snapshots.
- `developer` — Integration hub where `feature/*` and `fix/*` MRs land first.
- `beta`      — Release candidates promoted from `developer` after passing `./audit-rootfs.sh` and QEMU boot (`0 failed units`).
- `main`      — **Stable** channel; only receives tested `--no-ff` merges from `beta` with version tags (`v0.x-stable`).

## 6. Build & Fix Version Numbers (`X.X.X.X`)
- Format: `MAJOR.MINOR.BUILD.FIX` (e.g., `0.3.0.0` -> `0.3.0.1` -> `0.3.0.2`).
- The **4th digit (`.FIX`)** increments on every `fix(...)` commit/tag following the latest build version (`v0.3.0.1`, `v0.3.0.2`, etc.).
- Fix commit format: `fix(<scope>) [X.X.X.X]: <summary>` or `fix(<scope>): <summary> (X.X.X.X)`.

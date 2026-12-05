# bbozos GNU/Linux Git & Release Rules

## 1. Release Channels (Branches)
- **`nightly`**: Really experimental work, bleeding-edge features, and early prototypes.
- **`beta`**: Feature-complete builds with slight uncertainties undergoing testing.
- **`developer`**: Stable base OS **with developer tools** (`gcc`, `g++`, `make`, `bison`, build headers).
- **`main` (`stable`)**: Clean, verified **stable releases** only.
- **`feature/<name>`**: Short-lived topic branches created off `nightly` or `developer`.

## 2. Commit Message Format
- `<type>(<scope>): <summary>` or `fix(<scope>) [X.X.X.X]: <summary>`
- Allowed types: `feat`, `fix`, `boot`, `chore`

## 3. Build & Fix Version Numbers (`X.X.X.X`)
- Format: `MAJOR.MINOR.BUILD.FIX` (e.g., `0.4.0.0` -> `0.4.0.1`).
- The **4th digit (`.FIX`)** increments on every `fix(...)` release following the latest build version.

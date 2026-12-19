#!/usr/bin/env python3
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("MESON_SOURCE_ROOT") or Path(__file__).resolve().parent.parent)
DEFAULT_LOG = ROOT / "build" / "build-all-arches.log"

STAGE_RE = re.compile(r"^=== Building bbozos GNU/Linux for (\S+)")
DONE_RE = re.compile(r"^=== Finished (\S+)")
C_DIAG_RE = re.compile(r"^([^:\s]+:\d+(?::\d+)?):\s*(warning|error|fatal error):\s*(.+)$")
LD_ERR_RE = re.compile(r"^(?:.*ld(?:\.bfd|\.gold)?|collect2):\s*(warning|error):\s*(.+)$")
CONF_ERR_RE = re.compile(r"^configure:\s*(WARNING|error):\s*(.+)$")
MAKE_ERR_RE = re.compile(r"^(?:make(?:\[\d+\])?|ninja):\s*\*\*\*\s*(.+)$")


def summarize(log_path: Path) -> int:
    if not log_path.exists():
        print(f"No build log found at {log_path}")
        print("Run `ninja -C build build-all-arches` first to generate it.")
        return 1

    current_arch = "general"
    arch_status: dict[str, str] = {}
    errors: dict[str, list[str]] = defaultdict(list)
    warnings: dict[str, Counter] = defaultdict(Counter)

    for raw in log_path.read_text(errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue

        m = STAGE_RE.match(line)
        if m:
            current_arch = m.group(1)
            arch_status.setdefault(current_arch, "INCOMPLETE / FAILED")
            continue

        m = DONE_RE.match(line)
        if m:
            arch_status[m.group(1)] = "OK"
            continue

        m = C_DIAG_RE.match(line)
        if m:
            loc, kind, msg = m.groups()
            clean_msg = re.sub(r"\[-[^\]]+\]$", "", msg).strip()
            if "error" in kind:
                errors[current_arch].append(f"{loc}: {clean_msg}")
            else:
                warnings[current_arch][clean_msg] += 1
            continue

        m = LD_ERR_RE.match(line)
        if m:
            kind, msg = m.groups()
            if kind == "error" or "undefined reference" in msg:
                errors[current_arch].append(f"ld: {msg}")
            else:
                warnings[current_arch][f"ld: {msg}"] += 1
            continue

        m = CONF_ERR_RE.match(line)
        if m:
            kind, msg = m.groups()
            if kind == "error":
                errors[current_arch].append(f"configure: {msg}")
            else:
                warnings[current_arch][f"configure: {msg}"] += 1
            continue

        m = MAKE_ERR_RE.match(line)
        if m:
            errors[current_arch].append(f"build: {m.group(1)}")

    total_errors = sum(len(v) for v in errors.values())
    total_warnings = sum(sum(c.values()) for c in warnings.values())

    print("========================================================")
    print("  bbozos GNU/Linux Build Errors & Warnings Summary")
    print("========================================================")
    print(f"Log file       : {log_path}")
    print(f"Total Errors   : {total_errors}")
    print(f"Total Warnings : {total_warnings}")
    print("")

    if arch_status:
        print("=== Architecture Status ===")
        for arch, st in arch_status.items():
            print(f"  [{st:<19}] {arch} (errors={len(errors[arch])}, warnings={sum(warnings[arch].values())})")
        print("")

    if total_errors:
        print("=== Errors ===")
        for arch, errs in errors.items():
            print(f"[{arch}]")
            seen = set()
            for e in errs:
                if e not in seen:
                    seen.add(e)
                    print(f"  - {e}")
        print("")

    if total_warnings:
        print("=== Top Warnings (Deduplicated) ===")
        for arch, counts in warnings.items():
            print(f"[{arch}]")
            for msg, cnt in counts.most_common(15):
                print(f"  ({cnt}x) {msg}")
        print("")

    if total_errors == 0:
        print("[PASS] Build completed with 0 errors!")
        return 0
    return 1


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_LOG
    sys.exit(summarize(target))

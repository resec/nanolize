# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Mirror nanolize/skills into .dsh-plugin/skills for the DeepSeek Harness plugin; --check fails on drift.

The DSH plugin bundle (.dsh-plugin) is an npm package, so npm and git installs can only ship
files inside that directory. The skills it serves are therefore a copy of nanolize/skills,
written by this script. Run it after changing a SKILL.md or a file it references, and commit
the result: `python scripts/sync_dsh_skills.py`.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nanolize" / "skills"
TARGET = ROOT / ".dsh-plugin" / "skills"


def _files(root: Path) -> dict[str, Path]:
    if not root.is_dir():
        return {}
    return {path.relative_to(root).as_posix(): path for path in sorted(root.rglob("*")) if path.is_file()}


def differences() -> list[str]:
    source, target = _files(SOURCE), _files(TARGET)
    found = []
    for name in sorted(source):
        if name not in target:
            found.append(f"missing: {name}")
        elif source[name].read_bytes() != target[name].read_bytes():
            found.append(f"differs: {name}")
    for name in sorted(target):
        if name not in source:
            found.append(f"extra: {name}")
    return found


def sync() -> int:
    source, target = _files(SOURCE), _files(TARGET)
    removed = 0
    for name in sorted(target):
        if name not in source:
            (TARGET / name).unlink()
            removed += 1
    for name, path in source.items():
        dest = TARGET / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    if TARGET.is_dir():
        for directory in sorted((p for p in TARGET.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
            try:
                directory.rmdir()
            except OSError:
                pass
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report drift and exit nonzero instead of writing")
    args = parser.parse_args()
    if args.check:
        drift = differences()
        if not drift:
            print(f"{TARGET.relative_to(ROOT)} matches {SOURCE.relative_to(ROOT)}")
            return 0
        for line in drift:
            print(line, file=sys.stderr)
        print("run `python scripts/sync_dsh_skills.py` to rewrite the copy", file=sys.stderr)
        return 1
    removed = sync()
    extra = f", removed {removed}" if removed else ""
    print(f"wrote {len(_files(SOURCE))} files to {TARGET.relative_to(ROOT)}{extra}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

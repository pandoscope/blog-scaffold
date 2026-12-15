#!/usr/bin/env python3
"""Fail on an identity string in the scaffold or in a stamp rendered from it.

The strings are the entries of PUSH_BLOCKLIST, the secret the agentic gates read,
so no list of them is committed to this public repository (#7).
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from stamp import ROOT, find_copier, render_stamp, stage_scaffold

# The entries' format and the value-silent matching belong to the leak gate of the agentic template.
# Its directory is template-owned and ignores no bytecode, so the import writes none there.
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
sys.dont_write_bytecode = True
from gate_leaks import leak_violations, parse_blocklist  # noqa: E402

sys.dont_write_bytecode = False

# The answers of the reference stamp, which turn on every optional file of the scaffold.
ANSWERS = ROOT / "scripts" / "reference" / "answers.json"


class LeakScanError(Exception):
    """The list of identity strings is missing."""


def _surfaces(directory: Path, prefix: str) -> list[tuple[str, str]]:
    """Return a (label, text) pair for each file under `directory`, outside .git; a binary file's bytes decode loosely."""
    return [
        (prefix + path.relative_to(directory).as_posix(), path.read_bytes().decode("utf-8", errors="replace"))
        for path in sorted(directory.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(directory).parts
    ]


def scan_scaffold(root: Path, answers: dict, values: list[tuple[str, str]], copier: str) -> list[str]:
    """Return one line per identity string found in the scaffold of `root` or in a stamp rendered with `answers`.

    Params:
        root: a checkout of this repository.
        answers: the answers the stamp is rendered with.
        values: (string, name) pairs, as parse_blocklist returns them.
        copier: the Copier binary, from find_copier.
    Returns:
        One line per (file, entry) pair that matches, naming the file and the entry's name, never the string;
        empty when no file holds an entry.
        A file of the scaffold is named by its path in `root`, a file of the stamp as "stamp: <path>".
    Errors:
        StampError when the stamp fails to render.
    """
    with tempfile.TemporaryDirectory() as tmp:
        scaffold = Path(tmp) / "scaffold"
        stage_scaffold(root, scaffold)
        stamp = Path(tmp) / "stamp"
        render_stamp(stamp, answers, copier, root)
        surfaces = _surfaces(scaffold, "") + _surfaces(stamp, "stamp: ")
    return leak_violations(surfaces, values)


def main(argv: list[str]) -> int:
    """Run the command line.

    Usage:
        leaks.py [--copier PATH]   scan copier.yml, template/ and a stamp rendered with the reference answers
    Returns:
        0 when no file holds an identity string of PUSH_BLOCKLIST; 1 when one does.
    Errors:
        LeakScanError when PUSH_BLOCKLIST is unset or empty.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copier", help="the Copier binary (default: $COPIER, else copier on PATH)")
    args = parser.parse_args(argv)
    values = parse_blocklist(os.environ.get("PUSH_BLOCKLIST", ""))
    if not values:
        raise LeakScanError(
            "PUSH_BLOCKLIST is unset or empty, so the leak scan has no identity string to look for. "
            "Set it as the agentic gates have it: the repository secret PUSH_BLOCKLIST, `|`-separated."
        )
    problems = scan_scaffold(ROOT, json.loads(ANSWERS.read_text()), values, find_copier(args.copier))
    for problem in problems:
        print(problem)
    if problems:
        print(f"\nThe scaffold or its stamp holds {len(problems)} identity string(s) of PUSH_BLOCKLIST.")
        return 1
    print(f"No identity string of PUSH_BLOCKLIST in the scaffold or its stamp ({len(values)} entries checked).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

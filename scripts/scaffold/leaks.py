#!/usr/bin/env python3
"""Fail on an identity string in the scaffold or in a stamp rendered from it.

The strings are the entries of two secrets of this repository, so no list of them is committed to it (#7):
PUSH_BLOCKLIST, which the agentic gates read on every pull request,
and SCAFFOLD_BLOCKLIST, the scan's own, with the identity strings of the blog the scaffold came from.
Both take the format of PUSH_BLOCKLIST.
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from stamp import ROOT, find_copier, render_stamp, stage_scaffold

# The entries' format belongs to the leak gate of the agentic template.
# Its directory is template-owned and ignores no bytecode, so the import writes none there.
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
sys.dont_write_bytecode = True
from gate_leaks import parse_blocklist  # noqa: E402

sys.dont_write_bytecode = False

# The answers of the reference stamp, which turn on every optional file of the scaffold.
ANSWERS = ROOT / "scripts" / "reference" / "answers.json"

# The secret shared with the agentic gates, and the scan's own.
SHARED_SECRET = "PUSH_BLOCKLIST"
OWN_SECRET = "SCAFFOLD_BLOCKLIST"


class LeakScanError(Exception):
    """The list of identity strings is missing."""


def _surfaces(directory: Path, prefix: str) -> list[tuple[str, str]]:
    """Return a (label, text) pair for each file under `directory`, outside .git; a binary file's bytes decode loosely."""
    return [
        (prefix + path.relative_to(directory).as_posix(), path.read_bytes().decode("utf-8", errors="replace"))
        for path in sorted(directory.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(directory).parts
    ]


def find_hits(surfaces: list[tuple[str, str]], entries: list[tuple[str, str, str]]) -> list[str]:
    """Return one line per (line of a surface, entry) pair that matches, value-silent.

    Params:
        surfaces: (label, text) pairs.
        entries: (string, entry name, secret name) triples.
    Returns:
        "<label>:<line> carries <secret name> <entry name>" for each line of a text that holds an entry's string,
        regardless of case, the line counted from 1; never the string itself. Empty when no line holds one.
    """
    hits = []
    for label, text in surfaces:
        for number, line in enumerate(text.splitlines(), start=1):
            lowered = line.lower()
            for string, name, secret in entries:
                if string.lower() in lowered:
                    hits.append(f"{label}:{number} carries {secret} {name}")
    return hits


def scan_scaffold(root: Path, answers: dict, entries: list[tuple[str, str, str]], copier: str) -> list[str]:
    """Return one line per identity string found in the scaffold of `root` or in a stamp rendered with `answers`.

    Params:
        root: a checkout of this repository.
        answers: the answers the stamp is rendered with.
        entries: (string, entry name, secret name) triples, from read_entries.
        copier: the Copier binary, from find_copier.
    Returns:
        The hits of find_hits: file, line, secret and entry name, never the string; empty when no file holds an entry.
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
    return find_hits(surfaces, entries)


def read_entries(environ: dict) -> tuple[list[tuple[str, str, str]], str | None]:
    """Read the entries of PUSH_BLOCKLIST and SCAFFOLD_BLOCKLIST from `environ`.

    Returns:
        The (string, entry name, secret name) triples of both secrets,
        and a notice when SCAFFOLD_BLOCKLIST is unset or empty, else None.
    Errors:
        LeakScanError when PUSH_BLOCKLIST is unset or empty.
    """
    shared = parse_blocklist(environ.get(SHARED_SECRET, ""))
    if not shared:
        raise LeakScanError(
            f"{SHARED_SECRET} is unset or empty, so the leak scan has no identity string to look for. "
            f"Set it as the agentic gates have it: the repository secret {SHARED_SECRET}, `|`-separated."
        )
    own = parse_blocklist(environ.get(OWN_SECRET, ""))
    # DECISION:FALLBACK — Missing: SCAFFOLD_BLOCKLIST, the identity strings of the blog the scaffold came from,
    # which the principal sets on this repository. In its place the scan looks for the entries of PUSH_BLOCKLIST alone.
    # Told: a ::warning:: line in the job's log and its annotations. Test: test_without_its_own_list_says_so_and_passes.
    notice = None
    if not own:
        notice = (
            f"::warning::{OWN_SECRET} is unset or empty: the scan looks for the entries of {SHARED_SECRET} alone, "
            "and none of the identity strings of the blog the scaffold came from."
        )
    entries = [(string, name, SHARED_SECRET) for string, name in shared]
    entries += [(string, name, OWN_SECRET) for string, name in own]
    return entries, notice


def main(argv: list[str]) -> int:
    """Run the command line.

    Usage:
        leaks.py [--copier PATH]   scan copier.yml, template/ and a stamp rendered with the reference answers
    Returns:
        0 when no file holds an identity string of PUSH_BLOCKLIST or SCAFFOLD_BLOCKLIST; 1 when one does.
    Errors:
        LeakScanError when PUSH_BLOCKLIST is unset or empty.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--copier", help="the Copier binary (default: $COPIER, else copier on PATH)")
    args = parser.parse_args(argv)
    entries, notice = read_entries(dict(os.environ))
    if notice:
        print(notice)
    problems = scan_scaffold(ROOT, json.loads(ANSWERS.read_text()), entries, find_copier(args.copier))
    for problem in problems:
        print(problem)
    if problems:
        print(f"\nThe scaffold or its stamp holds {len(problems)} identity string(s).")
        return 1
    print(f"No identity string in the scaffold or its stamp ({len(entries)} entries checked).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

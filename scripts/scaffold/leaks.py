#!/usr/bin/env python3
"""Fail on an identity string in the scaffold or in a stamp rendered from it."""

import sys
from pathlib import Path


class LeakScanError(Exception):
    """The list of identity strings is missing."""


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
    Errors:
        StampError when the stamp fails to render.
    """
    raise NotImplementedError


def main(argv: list[str]) -> int:
    """Run the command line.

    Usage:
        leaks.py [--copier PATH]   scan copier.yml, template/ and a stamp rendered with the reference answers
    Returns:
        0 when no file holds an identity string of PUSH_BLOCKLIST; 1 when one does.
    Errors:
        LeakScanError when PUSH_BLOCKLIST is unset or empty.
    """
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

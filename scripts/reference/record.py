#!/usr/bin/env python3
"""Record the reference output of template/, or check a build against it."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "template"
REFERENCE = ROOT / "reference"


def main(argv: list[str], template_dir: Path = TEMPLATE, ref_dir: Path = REFERENCE) -> int:
    """Run the command line.

    Usage:
        record.py [--hugo PATH]          build and write the record to reference/
        record.py --check [--hugo PATH]  build and compare with reference/
        record.py --pinned-hugo-version  print the pinned Hugo version
    Returns:
        0 when the record was written, or the build matches the reference;
        1 when the build differs or a defect no longer shows as defects.json says.
    Errors:
        HugoError and ExtractError propagate with their detail.
    """
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

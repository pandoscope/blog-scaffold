#!/usr/bin/env python3
"""Record the reference output of template/, or check a build against it."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from build import build_site, check_hugo, find_hugo, find_npm, pinned_hugo_version
from compare import DEFECTS, check_defects, diff_records, read_reference, write_reference
from extract import build_record, record

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "template"
REFERENCE = ROOT / "reference"
RECORD_COMMAND = "python3 scripts/reference/record.py"
# The answers the reference stamp is rendered with (#7).
ANSWERS = ROOT / "scripts" / "reference" / "answers.json"

# The second build turns on the docs section: params.docs.enable of template/config/_default/params.yaml,
# which Hugo reads from this variable. Its record lives in reference/docs-on/ (#8).
DOCS_ON_PREFIX = "docs-on/"
DOCS_ON = {"HUGO_PARAMS_DOCS_ENABLE": "true"}


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare a build with reference/ instead of writing it")
    parser.add_argument("--hugo", help="the Hugo binary (default: $HUGO, else hugo on PATH)")
    parser.add_argument("--npm", help="the npm binary (default: $NPM, else npm on PATH)")
    parser.add_argument("--copier", help="the Copier binary that renders the stamp (default: $COPIER, else copier on PATH)")
    parser.add_argument("--pinned-hugo-version", action="store_true", help="print the pinned Hugo version and exit")
    return parser.parse_args(argv)


def main(argv: list[str], template_dir: Path = TEMPLATE, ref_dir: Path = REFERENCE, root: Path = ROOT) -> int:
    """Run the command line.

    Usage:
        record.py [--hugo PATH] [--npm PATH]          build and write the record to reference/
        record.py --check [--hugo PATH] [--npm PATH]  build and compare with reference/
        Each builds twice: as the site sets the docs switch, and with it on, into reference/docs-on/.
        record.py --pinned-hugo-version  print the pinned Hugo version
    Returns:
        0 when the record was written, or the build matches the reference;
        1 when the build differs or a defect no longer shows as defects.json says.
    Errors:
        HugoError and ExtractError propagate with their detail.
    """
    args = _parse(argv)
    version = pinned_hugo_version(template_dir)
    if args.pinned_hugo_version:
        print(version)
        return 0
    hugo = find_hugo(args.hugo)
    check_hugo(hugo, version)
    npm = find_npm(args.npm)
    with tempfile.TemporaryDirectory() as tmp:
        site_dir = Path(tmp) / "public"
        build_site(template_dir, hugo, site_dir, npm)
        built = record(site_dir, template_dir)
        docs_dir = Path(tmp) / "public-docs-on"
        build_site(template_dir, hugo, docs_dir, npm, env=DOCS_ON)
        built.update({DOCS_ON_PREFIX + name: content for name, content in build_record(docs_dir).items()})

    failed = False
    if args.check:
        diff = diff_records(read_reference(ref_dir), built)
        if diff:
            sys.stdout.writelines(diff)
            print(f"\nThe build of template/ differs from reference/. If the change is intended, run {RECORD_COMMAND} and commit reference/.")
            failed = True
    else:
        write_reference(ref_dir, built)
        print(f"Recorded the build of template/ with Hugo v{version} in {ref_dir}")

    problems = check_defects(json.loads((ref_dir / DEFECTS).read_text()), built)
    for problem in problems:
        print(problem)
    if problems:
        print(f"\nA known defect no longer shows in the build. If it is fixed, remove its entry from reference/{DEFECTS}.")
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

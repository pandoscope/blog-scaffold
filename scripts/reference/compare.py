"""Read, write and compare the recorded reference."""

import difflib
from pathlib import Path

DEFECTS = "defects.json"
README = "README.md"
KEPT = {DEFECTS, README}


def read_reference(ref_dir: Path) -> dict[str, str]:
    """Return the recorded files of `ref_dir`, without defects.json and README.md.

    Returns:
        Each file's path relative to `ref_dir`, e.g. "jsonld/posts/a/index.json", mapped to its content.
    """
    files = sorted(path for path in ref_dir.rglob("*") if path.is_file())
    names = {path.relative_to(ref_dir).as_posix(): path for path in files}
    return {name: path.read_text() for name, path in names.items() if name not in KEPT}


def write_reference(ref_dir: Path, record: dict[str, str]) -> None:
    """Write `record` to `ref_dir` and remove recorded files it no longer holds.

    A name with a slash is written to that subdirectory. defects.json and README.md
    are left as they are, and a subdirectory left empty is removed.
    """
    ref_dir.mkdir(parents=True, exist_ok=True)
    for name in read_reference(ref_dir):
        if name not in record:
            (ref_dir / name).unlink()
    # Deepest first, so a directory whose subdirectories were removed is empty in turn.
    for directory in sorted((path for path in ref_dir.rglob("*") if path.is_dir()), reverse=True):
        if not any(directory.iterdir()):
            directory.rmdir()
    for name, content in record.items():
        path = ref_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def diff_records(expected: dict[str, str], actual: dict[str, str]) -> list[str]:
    """Return a unified diff from `expected` to `actual`; empty when they are equal."""
    lines = []
    for name in sorted(set(expected) | set(actual)):
        lines += difflib.unified_diff(
            expected.get(name, "").splitlines(keepends=True),
            actual.get(name, "").splitlines(keepends=True),
            fromfile=f"reference/{name}",
            tofile=f"build/{name}",
        )
    return lines


def check_defects(defects: list[dict], record: dict[str, str]) -> list[str]:
    """Return one problem per piece of defect evidence that `record` does not show.

    Params:
        defects: entries of defects.json, each with "ticket", "defect" and
            "evidence", a list of {"file", "contains"} or {"file", "lacks"}.
        record: reference file name mapped to content.
    Returns:
        An empty list when every defect shows as its evidence says.
    """
    # DECISION:ARCH — Defects are marked in a hand-written file that points into the record,
    # not inline in it: the recorded files stay what the build produced, and a defect
    # that stops showing fails until its entry goes.
    problems = []
    for entry in defects:
        for evidence in entry["evidence"]:
            name = evidence["file"]
            label = f"Defect {entry['defect']!r} ({entry['ticket']})"
            if name not in record:
                problems.append(f"{label}: the record has no file {name}")
            elif "contains" in evidence and evidence["contains"] not in record[name]:
                problems.append(f"{label}: {name} no longer contains {evidence['contains']!r}")
            elif "lacks" in evidence and evidence["lacks"] in record[name]:
                problems.append(f"{label}: {name} now contains {evidence['lacks']!r}")
    return problems

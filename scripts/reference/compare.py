"""Read, write and compare the recorded reference."""

from pathlib import Path

DEFECTS = "defects.json"
README = "README.md"


def read_reference(ref_dir: Path) -> dict[str, str]:
    """Return the recorded files of `ref_dir`, without defects.json and README.md."""
    raise NotImplementedError


def write_reference(ref_dir: Path, record: dict[str, str]) -> None:
    """Write `record` to `ref_dir` and remove recorded files it no longer holds.

    defects.json and README.md are left as they are.
    """
    raise NotImplementedError


def diff_records(expected: dict[str, str], actual: dict[str, str]) -> list[str]:
    """Return a unified diff from `expected` to `actual`; empty when they are equal."""
    raise NotImplementedError


def check_defects(defects: list[dict], record: dict[str, str]) -> list[str]:
    """Return one problem per piece of defect evidence that `record` does not show.

    Params:
        defects: entries of defects.json, each with "ticket", "defect" and
            "evidence", a list of {"file", "contains"} or {"file", "lacks"}.
        record: reference file name mapped to content.
    Returns:
        An empty list when every defect shows as its evidence says.
    """
    raise NotImplementedError

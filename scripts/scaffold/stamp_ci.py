"""Run the steps of a stamp's CI workflow on the stamp, as a GitHub runner would (#32).

Usage:
    python3 scripts/scaffold/stamp_ci.py <stamp> [--work <dir>]
"""

from dataclasses import dataclass
from pathlib import Path

WORKFLOW = Path(".github") / "workflows" / "blog-ci.yml"


class WorkflowError(Exception):
    """The workflow has a shape that the runner of this module does not run."""


class StepError(Exception):
    """A step of the workflow failed."""


@dataclass(frozen=True)
class Step:
    """One step of a job: a `run` script, or the `uses` of an action."""

    name: str
    run: str | None
    uses: str | None


def read_workflow(text: str) -> tuple[dict[str, str], list[Step]]:
    """Return the workflow's env and the steps of its one job."""
    raise NotImplementedError


def run_steps(stamp: Path, workflow: Path, work: Path) -> None:
    """Run each `run` step of `workflow` in `stamp`, in order."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> None:
    """Run the CI workflow of the stamp that `argv` names."""
    raise NotImplementedError


if __name__ == "__main__":
    main()

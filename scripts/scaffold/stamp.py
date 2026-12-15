"""Render a stamp of the scaffold: what `copier copy` makes of copier.yml and template/."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class StampError(Exception):
    """Copier is missing, or it failed to render the stamp."""


def find_copier(explicit: str | None) -> str:
    """Return the Copier binary to run.

    Params:
        explicit: a path given on the command line, or None.
    Returns:
        `explicit`, else $COPIER, else the `copier` found on PATH.
    Errors:
        StampError when none of them names an executable.
    """
    raise NotImplementedError


def stage_scaffold(root: Path, stage: Path) -> None:
    """Copy the scaffold of `root` to `stage`: copier.yml and the files of template/ that git does not ignore.

    Params:
        root: a checkout of this repository.
        stage: the destination, created when missing.
    Errors:
        CalledProcessError when git cannot list the files of `root`.
    """
    raise NotImplementedError


def render_stamp(dest: Path, answers: dict, copier: str, root: Path = ROOT) -> None:
    """Render the scaffold of `root` into `dest` with `answers`, as `copier copy` does.

    Params:
        dest: the stamp's directory; it may hold files already, as a repository stamped by the agentic template does.
        answers: the answers to Copier's questions; a question left out takes its default.
        copier: the Copier binary, from find_copier.
        root: a checkout of this repository.
    Errors:
        StampError with Copier's output when Copier exits non-zero.
    """
    raise NotImplementedError

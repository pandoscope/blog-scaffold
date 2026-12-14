"""Build template/ with the pinned Hugo version."""

from pathlib import Path


class HugoError(Exception):
    """Hugo is missing, is not the pinned version, or the build failed."""


def pinned_hugo_version(template_dir: Path) -> str:
    """Return the Hugo version the site pins.

    Params:
        template_dir: the site's root, holding netlify.toml.
    Returns:
        The HUGO_VERSION of netlify.toml's [build.environment], e.g. "0.136.5".
    Errors:
        HugoError when netlify.toml or HUGO_VERSION is missing.
    """
    raise NotImplementedError


def find_hugo(explicit: str | None) -> str:
    """Return the Hugo binary to run.

    Params:
        explicit: a path given on the command line, or None.
    Returns:
        `explicit`, else $HUGO, else the `hugo` found on PATH.
    Errors:
        HugoError when none of them names an executable.
    """
    raise NotImplementedError


def check_hugo(hugo: str, version: str) -> None:
    """Require `hugo` to be the extended edition of `version`.

    Errors:
        HugoError naming the version found when it is another version,
        or not the extended edition.
    """
    raise NotImplementedError


def build_site(template_dir: Path, hugo: str, out_dir: Path) -> None:
    """Build a copy of `template_dir` into `out_dir` with the production flags.

    Params:
        template_dir: the site's root; files git ignores are not copied.
        hugo: the Hugo binary, already checked by check_hugo.
        out_dir: the destination, created by Hugo.
    Errors:
        HugoError with Hugo's output when the build exits non-zero.
    """
    raise NotImplementedError

"""Render a stamp of the scaffold: what `copier copy` makes of copier.yml and template/."""

import json
import os
import re
import shutil
import subprocess
import tempfile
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
    candidate = explicit or os.environ.get("COPIER") or "copier"
    found = shutil.which(candidate)
    if found is None:
        raise StampError(
            f"Copier not found: copier={candidate!r} (from --copier, $COPIER or PATH). "
            "Install the version that _min_copier_version of copier.yml allows, e.g. pipx install copier"
        )
    return found


def layouts_under_test(template: Path) -> Path:
    """Return the layouts that the tests of the shortcodes (#4) and of the link hook (#8) build with.

    Params:
        template: the template/ directory of this repository.
    Returns:
        The directory that $STAMP_LAYOUTS names, the layouts of a stamp (#10);
        `template`/layouts when $STAMP_LAYOUTS is unset or empty.
    Errors:
        StampError when $STAMP_LAYOUTS names no directory.
    """
    named = os.environ.get("STAMP_LAYOUTS")
    if not named:
        return template / "layouts"
    layouts = Path(named)
    if not layouts.is_dir():
        raise StampError(f"STAMP_LAYOUTS={named} names no directory: give the layouts/ of a stamp, or unset it for template/layouts")
    return layouts


def built_stamp_under_test() -> Path | None:
    """Return the built stamp that the tests of the self-healing links (#5) and of the docs section (#8) read.

    Returns:
        The directory that $STAMP names, a stamp after its `npm run build` (#10);
        None when $STAMP is unset or empty, and the tests read the reference and template/.
    Errors:
        StampError when $STAMP names no directory with a public/ build in it.
    """
    named = os.environ.get("STAMP")
    if not named:
        return None
    stamp = Path(named)
    if not (stamp / "public").is_dir():
        raise StampError(f"STAMP={named} names no built stamp: give a stamp after npm run build, with its public/, or unset it")
    return stamp


def stage_scaffold(root: Path, stage: Path) -> None:
    """Copy the scaffold of `root` to `stage`: copier.yml and the files of template/ that git does not ignore.

    The stage is no git repository, so Copier renders its files as they are,
    not the newest tag of the repository.

    Params:
        root: a checkout of this repository.
        stage: the destination, created when missing.
    Errors:
        CalledProcessError when git cannot list the files of `root`.
    """
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "template"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    stage.mkdir(parents=True, exist_ok=True)
    shutil.copy2(root / "copier.yml", stage / "copier.yml")
    for name in filter(None, listed.split("\0")):
        source = root / name
        if not source.is_file():
            continue
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def answers_document(answers: dict) -> str:
    """Return `answers` as a data file that Copier reads back as given.

    Copier reads it as YAML. JSON is YAML, so no YAML writer is needed, with one exception:
    JSON escapes a character beyond U+FFFF as a surrogate pair, which YAML reads as two surrogates.
    So such a character is written as itself. Every other one that is not printable ASCII stays escaped,
    since YAML refuses some of them, or folds them into a space, when they are written as themselves.

    Params:
        answers: the answers to Copier's questions.
    Returns:
        The document, to be written as UTF-8.
    Errors:
        TypeError when an answer has no JSON form.
    """
    document = json.dumps(answers, ensure_ascii=False)
    return re.sub("[\x7f-\uffff]", lambda found: f"\\u{ord(found[0]):04x}", document)


def render_stamp(dest: Path, answers: dict, copier: str, root: Path = ROOT) -> None:
    """Render the scaffold of `root` into `dest` with `answers`, as `copier copy` does.

    The stamp is a git repository, as a blog's is, so git tells its ignored files apart.

    Params:
        dest: the stamp's directory; it may hold files already, as a repository stamped by the agentic template does.
        answers: the answers to Copier's questions; a question left out takes its default.
        copier: the Copier binary, from find_copier.
        root: a checkout of this repository.
    Errors:
        StampError with Copier's output when Copier exits non-zero.
    """
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "scaffold"
        stage_scaffold(root, stage)
        data_file = Path(tmp) / "answers.json"
        data_file.write_text(answers_document(answers), encoding="utf-8")
        command = [copier, "copy", "--defaults", "--quiet", "--data-file", str(data_file), str(stage), str(dest)]
        result = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise StampError(
            f"Copier failed to render the stamp: dest={dest} answers={answers} exit={result.returncode}\n"
            f"{result.stdout}{result.stderr}"
        )
    subprocess.run(["git", "init", "-q", str(dest)], check=True)

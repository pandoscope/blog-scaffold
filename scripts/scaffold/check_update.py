"""Update a stamped fixture from the previous release to this checkout with `copier update`, and fail on a conflict file (#10).

The fixture is a stamp of the previous release, with the edits a blog makes to the pages the scaffold seeds:
text added to the home page and to the author profile, the imprint deleted, and a page of its own.
The update goes to the HEAD of the repository with --conflict rej, and the check fails on each
file it leaves with a .rej beside it or a conflict marker in it.

Usage:
    python3 scripts/scaffold/check_update.py [--from <ref>] [--fallback-ref <ref>] [--answers <file>] [--repo <dir>] [--work <dir>]

Needs Copier ($COPIER or PATH) and a clone of the repository with its tags.
"""


import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "scaffold"))

from stamp import find_copier  # noqa: E402

ANSWERS_FILE = ".copier-answers.blog.yml"

# The fixture's commits, and those Copier makes while it updates, need an identity that a runner has none of.
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Update check",
    "GIT_AUTHOR_EMAIL": "update-check@example.org",
    "GIT_COMMITTER_NAME": "Update check",
    "GIT_COMMITTER_EMAIL": "update-check@example.org",
}


class UpdateError(Exception):
    """The update left a conflict file, or the check lacks what it needs."""


def git(cwd: Path, *args: str) -> str:
    """Run git in `cwd` with the check's identity; return its output without the trailing newline.

    Errors:
        CalledProcessError with git's output when git exits non-zero.
    """
    result = subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, env={**os.environ, **GIT_ENV}, check=True
    )
    return result.stdout.strip()


def previous_release(repo: Path) -> str | None:
    """Return the newest release tag v* that HEAD of `repo` contains and that is not on HEAD itself.

    Returns:
        The tag, e.g. "v1.1.0"; None when `repo` has no such tag.
    Errors:
        CalledProcessError when `repo` is no git repository.
    """
    head = git(repo, "rev-parse", "HEAD")
    for tag in git(repo, "tag", "--merged", "HEAD", "--sort=-v:refname", "--list", "v*").splitlines():
        if git(repo, "rev-parse", f"{tag}^{{commit}}") != head:
            return tag
    return None


def require(path: Path, ref: str) -> Path:
    """Return `path`, a file of the fixture that its edits need.

    Errors:
        UpdateError naming the file and the ref when the stamp has no such file.
    """
    if not path.is_file():
        raise UpdateError(f"The stamp of ref={ref} has no {path}, which the fixture's edits need")
    return path


# DECISION:SCOPE — The fixture edits only the pages the scaffold seeds once and an update leaves alone,
# so a conflict means the scaffold broke that promise. Alternative: edits to files the scaffold keeps updating,
# such as params.yaml, where a change of the same line by the scaffold conflicts by design.
def edit_as_a_blog(stamp: Path, ref: str) -> None:
    """Make the edits of a blog to the pages the scaffold seeds in `stamp`, the stamp of `ref`.

    Errors:
        UpdateError when the stamp lacks a file the edits need.
    """
    home = require(stamp / "content" / "_index.md", ref)
    home.write_text(home.read_text() + "\nText the blog added.\n")
    profiles = sorted((stamp / "data" / "authors").glob("*.yaml"))
    if not profiles:
        raise UpdateError(f"The stamp of ref={ref} has no author profile in {stamp / 'data' / 'authors'}")
    for profile in profiles:
        profile.write_text(profile.read_text() + "\n# A line the blog added.\n")
    require(stamp / "content" / "imprint.md", ref).unlink()
    (stamp / "content" / "own-page.md").write_text("---\ntitle: A page of the blog\n---\n\nText.\n")


def conflict_files(stamp: Path) -> list[str]:
    """Return the path of each file of `stamp`, outside .git, that is a .rej or holds a conflict marker."""
    found = []
    for path in sorted(stamp.rglob("*")):
        name = path.relative_to(stamp)
        if ".git" in name.parts or not path.is_file():
            continue
        if path.suffix == ".rej":
            found.append(name.as_posix())
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        if re.search(r"^<<<<<<< ", text, re.M):
            found.append(name.as_posix())
    return found


def check(repo: Path, ref: str, answers: Path, work: Path) -> None:
    """Stamp `ref` of `repo` with `answers`, edit it as a blog does, update it to HEAD, and fail on a conflict file.

    Params:
        repo: a clone of the scaffold, with its tags.
        ref: the release, or another commit, the fixture is stamped from.
        answers: a JSON file of answers to the questions of copier.yml.
        work: a directory for the fixture, created when missing.
    Errors:
        UpdateError naming each conflict file, or a file the fixture's edits need;
        StampError when Copier is missing; CalledProcessError when Copier or git fails.
    """
    copier = find_copier(None)
    stamp = work / "fixture"
    env = {**os.environ, **GIT_ENV}
    print(f"== stamp {repo} at {ref} with {answers} into {stamp}", flush=True)
    copy = [copier, "copy", "--defaults", "--quiet", "--vcs-ref", ref, "--data-file", str(answers), str(repo), str(stamp)]
    subprocess.run(copy, env=env, stdin=subprocess.DEVNULL, check=True)
    git(stamp, "init", "--quiet")
    git(stamp, "add", "--all")
    git(stamp, "commit", "--quiet", "-m", f"stamp of {ref}")
    edit_as_a_blog(stamp, ref)
    git(stamp, "add", "--all")
    git(stamp, "commit", "--quiet", "-m", "the edits of a blog")
    head = git(repo, "rev-parse", "HEAD")
    print(f"== copier update of the fixture from {ref} to HEAD {head}", flush=True)
    update = [copier, "update", "--defaults", "--quiet", "--vcs-ref", "HEAD", "--conflict", "rej", "--answers-file", ANSWERS_FILE]
    subprocess.run(update, cwd=stamp, env=env, stdin=subprocess.DEVNULL, check=True)
    conflicts = conflict_files(stamp)
    if conflicts:
        raise UpdateError(
            f"copier update from {ref} to {head} left conflict files in {stamp}: {', '.join(conflicts)}"
        )
    print(f"== copier update from {ref} to {head} left no conflict file", flush=True)


def main(argv: list[str] | None = None) -> None:
    """Check the update that `argv` describes.

    Params:
        argv: the command line without the program; None reads sys.argv.
    Errors:
        UpdateError naming each conflict file, or naming the missing release when there is no previous release and no fallback ref;
        StampError when Copier is missing; CalledProcessError when Copier or git fails.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="from_ref", help="the ref to stamp the fixture from; the previous release when left out")
    parser.add_argument("--fallback-ref", help="the ref to stamp the fixture from when the repository has no previous release")
    parser.add_argument("--answers", type=Path, default=ROOT / "scripts" / "reference" / "answers.json", help="a JSON file of answers")
    parser.add_argument("--repo", type=Path, default=ROOT, help="a clone of the scaffold with its tags; this checkout by default")
    parser.add_argument("--work", type=Path, help="the directory for the fixture; a new temporary directory when left out")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    ref = args.from_ref or previous_release(repo)
    if ref is None:
        # DECISION:FALLBACK — Missing: a release tag before HEAD, as before the first release.
        # In its place: the fixture is stamped from --fallback-ref, which the workflow sets to the base of the pull request
        # or to the commit before the push. Told: a ::warning:: line, an annotation in CI, names the missing release and the ref.
        # Without --fallback-ref the check fails. Test: test_check_update.py, test_with_no_release_updates_from_the_fallback_ref_and_warns.
        if not args.fallback_ref:
            raise UpdateError(f"No release before HEAD in repo={repo}: no tag v* other than one on HEAD; give --from or --fallback-ref")
        ref = args.fallback_ref
        print(f"::warning::{repo} has no release before HEAD: the update check stamps the fixture from {ref}", flush=True)
    work = args.work or Path(tempfile.mkdtemp(prefix="update-check-"))
    check(repo, ref, args.answers.resolve(), work)


if __name__ == "__main__":
    main()

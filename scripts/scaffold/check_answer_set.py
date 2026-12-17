"""Render one answer set with `copier copy`, build the stamp, and run the tests on it (#10).

The steps, each of which stops the check when it fails:

1. render the stamp of the answer set, as `copier copy` does;
2. `npm ci` in the stamp;
3. `npm test` in the stamp: the tests that the stamp carries, those of the self-healing links (#5) among them;
4. `npm run build` in the stamp with the pinned Hugo: the docs sources, Hugo, the link validation and the search index;
5. the tests of the citation shortcodes (#4), with the layouts of the stamp;
6. the tests of the link hook (#8), with the layouts of the stamp;
7. on the Netlify host, the tests of the self-healing links and of the aliases (#5), on the built stamp;
8. with the docs section on, the tests of the docs section, its llms.txt and its feeds (#8), on the built stamp;
9. the test of the route plan (#33), on the built stamp.

Usage:
    python3 scripts/scaffold/check_answer_set.py <answer-set.json> [--work <dir>]

Needs Copier ($COPIER or PATH), the pinned Hugo ($HUGO or PATH), npm ($NPM or PATH) and Go, as the reference build does.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "reference"))

from build import check_hugo, find_hugo, find_npm, pinned_hugo_version  # noqa: E402
from stamp import find_copier, render_stamp  # noqa: E402


REFERENCE_TESTS = ROOT / "scripts" / "reference" / "tests"


class CheckError(Exception):
    """A step of the check of an answer set failed."""


def run_step(answer_set: Path, name: str, command: list[str], cwd: Path, env: dict[str, str]) -> None:
    """Run one step of the check, its output going to this process's own.

    Params:
        answer_set: the answer set under check, named in the error.
        name: the step's name, printed before it runs and named in the error.
        command: the program and its arguments.
        cwd: the directory the step runs in.
        env: variables set on top of this process's environment.
    Errors:
        CheckError naming the answer set, the step, the command, its directory and its exit code when the step exits non-zero.
    """
    shown = " ".join(f"{key}={value}" for key, value in env.items() if key != "PATH")
    print(f"== {name}: {shown} {' '.join(command)} (in {cwd})", flush=True)
    result = subprocess.run(command, cwd=cwd, env={**os.environ, **env}, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise CheckError(
            f"answer_set={answer_set}: the step {name} failed: exit={result.returncode} command={command} cwd={cwd}"
        )


# DECISION:SCOPE — "The tests of #4, #5 and #8" on each build: the tests of #5 that a stamp carries run as its npm test;
# the tests of #4 (tests/shortcodes/) and of the link hook of #8 (test_links.py) live in the scaffold and run with the layouts of the stamp;
# the tests of the healing and the aliases of #5 (test_purl.py, test_aliases.py) and of the docs section of #8
# (test_extract_docs.py, DocsSwitchOnTest of test_reference.py) live in the scaffold and read the built stamp,
# each on the answer sets whose stamp has what it tests.
# Alternative: copy those tests into each stamp, which would carry tests of the scaffold into every blog.
def stamp_test_steps(answers: dict, stamp: Path, hugo: str) -> list[tuple[str, list[str], Path, dict[str, str]]]:
    """Return the steps that run the tests of the scaffold on the built stamp of `answers`, in the order they run.

    Params:
        answers: the answers the stamp was rendered with.
        stamp: the stamp, after its npm run build.
        hugo: the pinned Hugo.
    Returns:
        Each step's name, command, directory and variables:
        the tests of the citation shortcodes (#4) and of the link hook (#8), with the layouts of the stamp, on every answer set;
        the tests of the self-healing links and of the aliases (#5), with $STAMP, when blog_hosting is netlify;
        the tests of the docs section, its llms.txt and its feeds (#8), with $STAMP, when blog_docs is on;
        the test of the route plan (#33), with $STAMP, on every answer set.
    Errors:
        KeyError naming blog_hosting or blog_docs when `answers` lacks it.
    """
    layouts = {"HUGO": hugo, "STAMP_LAYOUTS": str(stamp / "layouts")}
    built = {"HUGO": hugo, "STAMP": str(stamp)}
    run_tests = [sys.executable, "-m", "unittest"]
    shortcodes = [*run_tests, "discover", "-s", str(ROOT / "tests" / "shortcodes")]
    links = [*run_tests, "discover", "-s", str(REFERENCE_TESTS), "-p", "test_links.py"]
    steps = [
        ("the tests of the citation shortcodes (#4)", shortcodes, ROOT, layouts),
        ("the tests of the link hook (#8)", links, ROOT, layouts),
    ]
    if answers["blog_hosting"] == "netlify":
        heal = [*run_tests, "test_purl", "test_aliases"]
        steps.append(("the tests of the self-healing links and of the aliases (#5)", heal, REFERENCE_TESTS, built))
    if answers["blog_docs"]:
        docs = [*run_tests, "test_extract_docs", "test_reference.DocsSwitchOnTest"]
        steps.append(("the tests of the docs section, its llms.txt and its feeds (#8)", docs, REFERENCE_TESTS, built))
    steps.append(("the test of the route plan (#33)", [*run_tests, "test_routes"], REFERENCE_TESTS, built))
    return steps


def check(answer_set: Path, work: Path) -> None:
    """Render `answer_set` into `work`/stamp, build the stamp and run the tests on it, in the order of the module's steps.

    Params:
        answer_set: a JSON file of answers to the questions of copier.yml.
        work: a directory for the stamp, created when missing.
    Errors:
        CheckError when a step fails; StampError when Copier is missing or refuses the answers;
        HugoError when the pinned Hugo is missing.
    """
    hugo = find_hugo(None)
    check_hugo(hugo, pinned_hugo_version(ROOT / "template"))
    npm = find_npm(None)
    stamp = work / "stamp"
    print(f"== render the stamp of {answer_set} into {stamp}", flush=True)
    answers = json.loads(answer_set.read_text())
    render_stamp(stamp, answers, find_copier(None))
    # npm run build calls hugo by name, so the pinned Hugo goes first on the path.
    path = {"PATH": f"{os.path.dirname(hugo)}{os.pathsep}{os.environ['PATH']}"}
    run_step(answer_set, "npm ci", [npm, "ci", "--no-audit", "--no-fund"], stamp, path)
    run_step(answer_set, "npm test", [npm, "test"], stamp, path)
    run_step(answer_set, "npm run build", [npm, "run", "build"], stamp, path)
    for name, command, cwd, env in stamp_test_steps(answers, stamp, hugo):
        run_step(answer_set, name, command, cwd, env)


def main(argv: list[str] | None = None) -> None:
    """Check the answer set that `argv` names.

    Params:
        argv: the command line without the program; None reads sys.argv.
    Errors:
        CheckError naming the answer set, the step, its command and its exit code when a step fails;
        StampError when Copier is missing or refuses the answers;
        HugoError when the pinned Hugo is missing.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("answer_set", type=Path, help="a JSON file of answers, e.g. scripts/scaffold/answer-sets/static-publications.json")
    parser.add_argument("--work", type=Path, help="the directory for the stamp; a new temporary directory when left out")
    args = parser.parse_args(argv)
    work = args.work or Path(tempfile.mkdtemp(prefix="answer-set-"))
    check(args.answer_set.resolve(), work)
    print(f"== {args.answer_set}: every step passed", flush=True)


if __name__ == "__main__":
    main()

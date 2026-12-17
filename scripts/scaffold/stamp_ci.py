"""Run the steps of a stamp's CI workflow on the stamp, as a GitHub runner would (#32).

The scaffold's CI runs this on stamps, so a change that breaks the workflow of every blog fails here first.
Each `run` step names `shell: bash` and runs in the stamp as GitHub runs such a step (`bash --noprofile --norc -eo pipefail`),
with the workflow's env, $RUNNER_TEMP, and $GITHUB_PATH applied to the later steps.
A `run` step that names no shell is refused: GitHub runs it with `bash -e`, without pipefail.
Each `uses` step is skipped: the job that runs this module sets up the same tools itself.
A workflow that needs more than that, such as an expression in a script, a step's `if:`,
or a job's `continue-on-error:`, is refused, not run in part.

Usage:
    python3 scripts/scaffold/stamp_ci.py <stamp> [--work <dir>]

Needs bash, and what the workflow's steps run: npm, Go and the network, as the reference build does.
"""

import argparse
import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

WORKFLOW = Path(".github") / "workflows" / "blog-ci.yml"

# The keys of a step that this runner runs or may ignore: `with` and `id` serve only the actions it skips.
STEP_KEYS = {"name", "run", "shell", "uses", "with", "id"}

# The keys of the job that this runner honours or may ignore: a name and a runner change no step's outcome.
JOB_KEYS = {"name", "runs-on", "steps"}

# The top-level keys that this runner honours or may ignore:
# the triggers, the token's permissions and the concurrency group decide when a run starts, not how its steps end.
WORKFLOW_KEYS = {"name", "on", "permissions", "concurrency", "env", "jobs"}

# How GitHub runs a step that names `shell: bash`, the one shell this runner runs.
SHELL = ["bash", "--noprofile", "--norc", "-eo", "pipefail"]


class WorkflowError(Exception):
    """The workflow has a shape that the runner of this module does not run."""


class StepError(Exception):
    """A step of the workflow failed."""


@dataclass(frozen=True)
class Step:
    """One step of a job: a `run` script and its shell, or the `uses` of an action."""

    name: str
    run: str | None
    uses: str | None
    shell: str | None = None


def scalar(value: str) -> str:
    """Return a plain YAML scalar unquoted: a double-quoted one read as JSON, a single-quoted one with '' as ', a plain one without a trailing comment."""
    value = value.strip()
    if value.startswith('"'):
        return json.loads(value)
    if value.startswith("'"):
        return value[1:-1].replace("''", "'")
    return re.sub(r"\s+#.*$", "", value)


def literal_block(lines: list[str]) -> str:
    """Return the text of a YAML literal block (`|`) from its lines: dedented by its first line's indent, ending in one newline."""
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""
    indent = len(lines[0]) - len(lines[0].lstrip())
    return "".join(f"{line[indent:]}\n" for line in lines)


def read_step(lines: list[str]) -> Step:
    """Return the step whose lines are `lines`, the first one without its `- `, each at the step's key indent of eight spaces.

    Errors:
        WorkflowError naming the step and the key when the step has a key outside STEP_KEYS,
        a run script that does not name `shell: bash`,
        or a run script with a GitHub expression, which this runner does not evaluate.
    """
    keys: dict[str, str] = {}
    index = 0
    while index < len(lines):
        match = re.match(r"^        ([\w-]+):(.*)$", lines[index])
        index += 1
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        body = []
        while index < len(lines) and (not lines[index].strip() or lines[index].startswith("         ")):
            body.append(lines[index])
            index += 1
        keys[key] = literal_block(body) if value == "|" else scalar(value) if value else ""
    run, uses, shell = keys.get("run"), keys.get("uses"), keys.get("shell")
    name = keys.get("name") or uses or (run or "").split("\n")[0]
    unknown = sorted(set(keys) - STEP_KEYS)
    if unknown:
        raise WorkflowError(f"step={name}: this runner does not run a step with {', '.join(unknown)}")
    if (run is not None or shell is not None) and shell != "bash":
        raise WorkflowError(
            f"step={name}: shell={shell}, but this runner runs only a run step that names `shell: bash`, "
            "which GitHub runs with -o pipefail as this runner does"
        )
    if run is not None and "${{" in run:
        raise WorkflowError(f"step={name}: the run script holds an expression ${{{{ }}}}, which this runner does not evaluate")
    return Step(name=name, run=run, uses=uses, shell=shell)


def read_workflow(text: str) -> tuple[dict[str, str], list[Step]]:
    """Return the workflow's env and the steps of its one job.

    Reads a block-style workflow: the env is the two-space keys under a top-level `env:`,
    the job is the one two-space key under `jobs:`, and its steps are the items of its `steps:` list.
    Params:
        text: the workflow, as rendered into a stamp.
    Returns:
        The env, each value unquoted, empty when the workflow has none;
        and each step in order, with its name (else its action, else the first line of its script), its script, its action and its shell.
    Errors:
        WorkflowError when the workflow has a top-level key outside WORKFLOW_KEYS, has not exactly one job,
        the job has a key outside JOB_KEYS or no step that this reader finds,
        or a step has a key, a shell or an expression that this runner does not run.
    """
    unknown = sorted(set(re.findall(r"^([\w-]+):", text, re.M)) - WORKFLOW_KEYS)
    if unknown:
        raise WorkflowError(f"the workflow has {', '.join(unknown)}, which this runner does not honour")
    env_block = re.search(r"^env:\n((?:  .*\n)*)", text, re.M)
    env = dict(re.findall(r"^  ([\w-]+):(.*)$", env_block.group(1), re.M)) if env_block else {}
    env = {key: scalar(value) for key, value in env.items()}
    jobs_block = re.search(r"^jobs:\n((?:(?:  .*)?\n)*)", text, re.M)
    jobs = re.findall(r"^  ([\w-]+):\n((?:(?:    .*)?\n)*)", jobs_block.group(1), re.M) if jobs_block else []
    if len(jobs) != 1:
        raise WorkflowError(f"this runner runs a workflow of one job, not of jobs=[{', '.join(name for name, _ in jobs)}]")
    unknown = sorted(set(re.findall(r"^    ([\w-]+):", jobs[0][1], re.M)) - JOB_KEYS)
    if unknown:
        raise WorkflowError(f"the job {jobs[0][0]} has {', '.join(unknown)}, which this runner does not honour")
    steps_block = re.search(r"^    steps:\n((?:(?:      .*)?\n)*)", jobs[0][1], re.M)
    items: list[list[str]] = []
    for line in steps_block.group(1).splitlines() if steps_block else []:
        if line.startswith("      - "):
            items.append([f"        {line[8:]}"])
        elif items:
            items[-1].append(line)
    # A steps list this reader cannot read, such as one with its dashes at the indent of `steps:`, yields no step:
    # refused, so that a workflow it cannot run does not pass with no step run.
    if not items:
        raise WorkflowError(f"the job {jobs[0][0]} has no step that this runner reads: its steps are items at six spaces under `steps:`")
    return env, [read_step(item) for item in items]


def path_entries(github_path: Path) -> list[str]:
    """Return the directories that the steps added to $GITHUB_PATH, the newest first, as the runner puts them on PATH."""
    return [line for line in reversed(github_path.read_text().splitlines()) if line.strip()]


def run_steps(stamp: Path, workflow: Path, work: Path) -> None:
    """Run each `run` step of `workflow` in `stamp`, in order, printing the name of each step before it runs.

    Params:
        stamp: the rendered stamp, the directory each step runs in.
        workflow: the workflow file whose steps run.
        work: a directory for $RUNNER_TEMP, the files of $GITHUB_PATH, $GITHUB_OUTPUT and $GITHUB_ENV, and the scripts; created when missing.
    Errors:
        StepError naming the step, its exit code, the stamp and the workflow when a step exits non-zero; the later steps do not run.
        WorkflowError when the workflow has a shape that read_workflow refuses, or a step writes to $GITHUB_ENV, which this runner does not apply.
    """
    stamp = stamp.resolve()
    env, steps = read_workflow(workflow.read_text())
    runner_temp = work / "temp"
    runner_temp.mkdir(parents=True, exist_ok=True)
    files = {name: work / name.lower() for name in ["GITHUB_PATH", "GITHUB_OUTPUT", "GITHUB_ENV"]}
    for file in files.values():
        file.write_text("")
    for number, step in enumerate(steps):
        if step.run is None:
            print(f"== skip: {step.name} (the job that runs this sets it up)", flush=True)
            continue
        print(f"== step: {step.name}", flush=True)
        script = work / f"step-{number}.sh"
        script.write_text(step.run)
        path = os.pathsep.join([*path_entries(files["GITHUB_PATH"]), os.environ["PATH"]])
        variables = {**os.environ, **env, **{name: str(file) for name, file in files.items()}}
        variables.update({"PATH": path, "RUNNER_TEMP": str(runner_temp), "GITHUB_WORKSPACE": str(stamp), "CI": "true"})
        result = subprocess.run([*SHELL, str(script)], cwd=stamp, env=variables, stdin=subprocess.DEVNULL)
        if result.returncode != 0:
            raise StepError(f"step={step.name} failed: exit={result.returncode} stamp={stamp} workflow={workflow}\n{step.run}")
        if files["GITHUB_ENV"].read_text().strip():
            raise WorkflowError(f"step={step.name} wrote to $GITHUB_ENV, which this runner does not apply: {files['GITHUB_ENV'].read_text()!r}")


def main(argv: list[str] | None = None) -> None:
    """Run the CI workflow of the stamp that `argv` names.

    Params:
        argv: the command line without the program; None reads sys.argv.
    Errors:
        StepError naming the step and its exit code when a step fails;
        WorkflowError when the workflow has a shape that this runner does not run;
        FileNotFoundError when the stamp has no CI workflow.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stamp", type=Path, help="a rendered stamp of the scaffold")
    parser.add_argument("--work", type=Path, help="the runner's directory; a new temporary directory when left out")
    args = parser.parse_args(argv)
    work = args.work or Path(tempfile.mkdtemp(prefix="stamp-ci-"))
    run_steps(args.stamp, args.stamp / WORKFLOW, work)
    print(f"== {args.stamp / WORKFLOW}: every step passed", flush=True)


if __name__ == "__main__":
    main()

"""The runner of every workflow of a stamp is the answer to blog_actions_runner (#35)."""

import re
import tempfile
import unittest
from pathlib import Path

import support

# The runner of the organisation's private repositories, as agentic_actions_runner answers it.
SELF_HOSTED = "[self-hosted, pandoscope]"


def job_runners(workflow: str) -> dict[str, str | None]:
    """Return the runs-on value of each job of `workflow`, keyed by the job's name.

    Reads a block-style workflow: the jobs are the two-space keys under `jobs:`,
    and a job's runs-on is its four-space key of that name, comment and quotes left as written.

    Returns:
        A mapping from each job's name to its runs-on value,
        None for a job without runs-on, such as the call of a reusable workflow.
    Errors:
        AssertionError when the workflow has no `jobs:` key.
    """
    jobs = re.search(r"^jobs:\n((?:(?:  .*)?\n)*)", workflow, re.M)
    if not jobs:
        raise AssertionError(f"the workflow has no jobs: {workflow[:200]!r}")
    runners: dict[str, str | None] = {}
    for match in re.finditer(r"^  ([\w-]+):\n((?:(?:    .*)?\n)*)", jobs.group(1), re.M):
        runs_on = re.search(r"^    runs-on: (.*)$", match.group(2), re.M)
        runners[match.group(1)] = runs_on.group(1) if runs_on else None
    return runners


def stamp_runners(stamp: Path) -> dict[str, str | None]:
    """Return the runs-on value of each job of each workflow of `stamp`, keyed as `<workflow file>:<job>`.

    Reads every file that GitHub runs as a workflow: each `*.yml` and `*.yaml` file of `.github/workflows/`.

    Errors:
        AssertionError when the stamp has no workflow, or a workflow has no `jobs:` key.
    """
    folder = stamp / ".github" / "workflows"
    workflows = sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")])
    if not workflows:
        raise AssertionError(f"the stamp has no workflow: stamp={stamp}")
    runners = {}
    for path in workflows:
        for name, runs_on in job_runners(path.read_text()).items():
            runners[f"{path.name}:{name}"] = runs_on
    return runners


class RunnerTest(support.StampTestCase, unittest.TestCase):
    def assert_every_job_runs_on(self, stamp: Path, runner: str):
        for job, runs_on in stamp_runners(stamp).items():
            with self.subTest(job=job):
                self.assertEqual(runs_on, runner)

    def test_a_stamp_answered_self_hosted_asks_for_no_hosted_runner(self):
        self.assert_every_job_runs_on(self.stamp(blog_actions_runner=SELF_HOSTED), SELF_HOSTED)

    def test_a_stamp_answered_one_label_runs_every_job_on_it(self):
        self.assert_every_job_runs_on(self.stamp(blog_actions_runner="own-runner"), "own-runner")

    def test_a_stamp_without_the_answer_runs_on_ubuntu_latest(self):
        self.assert_every_job_runs_on(self.stamp(), "ubuntu-latest")

    def test_reads_the_ci_workflow_of_the_stamp(self):
        runners = stamp_runners(self.stamp(blog_actions_runner="own-runner"))
        self.assertIn("blog-ci.yml:build", runners)
        self.assertEqual(runners["blog-ci.yml:build"], "own-runner")

    def test_the_answers_file_records_the_runner(self):
        answers = (self.stamp(blog_actions_runner=SELF_HOSTED) / support.ANSWERS_FILE).read_text()
        self.assertIn(f"blog_actions_runner: '{SELF_HOSTED}'", answers)

    def test_refuses_an_empty_runner(self):
        with self.assertRaises(support.StampError):
            self.stamp(blog_actions_runner=" ")

    def test_refuses_a_list_that_names_no_runner(self):
        for i, answer in enumerate(("[]", " [ ] ", "[ , ]", "['']", '[""]')):
            with self.subTest(answer=answer), self.assertRaises(support.StampError):
                self.stamp(f"stamp-{i}", blog_actions_runner=answer)


class JobRunnersTest(unittest.TestCase):
    def test_reads_the_runner_of_each_job(self):
        workflow = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps: []\n\n  b:\n    runs-on: [self-hosted, x]\n"
        self.assertEqual(job_runners(workflow), {"a": "ubuntu-latest", "b": "[self-hosted, x]"})

    def test_a_job_without_runs_on_maps_to_none(self):
        workflow = "jobs:\n  call:\n    uses: ./.github/workflows/other.yml\n"
        self.assertEqual(job_runners(workflow), {"call": None})

    def test_a_runs_on_of_a_step_is_no_runner_of_the_job(self):
        workflow = "jobs:\n  a:\n    steps:\n      - run: echo\n        runs-on: x\n"
        self.assertEqual(job_runners(workflow), {"a": None})

    def test_a_workflow_without_jobs_fails(self):
        with self.assertRaises(AssertionError):
            job_runners("on: push\n")


class StampRunnersTest(unittest.TestCase):
    def test_reads_every_workflow_file_github_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            workflows = Path(tmp) / ".github" / "workflows"
            workflows.mkdir(parents=True)
            (workflows / "a.yml").write_text("jobs:\n  a:\n    runs-on: x\n")
            (workflows / "b.yaml").write_text("jobs:\n  b:\n    runs-on: ubuntu-latest\n")
            (workflows / "notes.md").write_text("jobs:\n  c:\n    runs-on: y\n")
            self.assertEqual(stamp_runners(Path(tmp)), {"a.yml:a": "x", "b.yaml:b": "ubuntu-latest"})


if __name__ == "__main__":
    unittest.main()

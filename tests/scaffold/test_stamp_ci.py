"""A stamp checks every pull request with its own tests and a full build (#32).

The tests of StampRunTest run the workflow's steps on stamps:
they need Copier, npm, Go and the network, as the reference build does, and install the pinned Hugo themselves.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace

import support
from stamp_ci import WORKFLOW, StepError, WorkflowError, read_workflow, run_steps

SCRIPT = support.ROOT / "scripts" / "scaffold" / "stamp_ci.py"

# DECISION:SCOPE — This repository is a stamp of the agentic template, so its workflows stand for those of an agentic stamp,
# together with the scaffold's own. Alternative: render the agentic template, which would make the scaffold's tests need it.
AGENTIC_WORKFLOWS = support.ROOT / ".github" / "workflows"

STEP_INSTALL = "Install the packages"
STEP_TEST = "Run the tests"
STEP_BUILD = "Build the site and check its links"
STEP_BUILD_TESTS = "Run the tests that read the build"


def check_names(workflow: str) -> list[str]:
    """Return the name of each job of `workflow`, as GitHub names its check: the job's `name:`, unquoted, else its key.

    Errors:
        AssertionError when the workflow has no `jobs:` key.
    """
    jobs = re.search(r"^jobs:\n((?:(?:  .*)?\n)*)", workflow, re.M)
    if not jobs:
        raise AssertionError(f"the workflow has no jobs: {workflow[:200]!r}")
    names = []
    for match in re.finditer(r"^  ([\w-]+):\n((?:(?:    .*)?\n)*)", jobs.group(1), re.M):
        name = re.search(r"^    name: (.*)$", match.group(2), re.M)
        names.append(name.group(1).strip().strip("\"'") if name else match.group(1))
    return names


def expand(value: str, github: dict[str, str]) -> str:
    """Return `value` with each ${{ }} expression evaluated against the context `github`, as GitHub expands it.

    Reads the expressions that a concurrency group needs: `github.<key>`, '…' strings, ==, !=, && and ||;
    a true or false comes out in lower case, and a value without an expression comes back unquoted.
    Errors:
        AttributeError naming the key when an expression reads a key that `github` lacks;
        SyntaxError or NameError when an expression holds anything else.
    """

    def evaluate(match: re.Match) -> str:
        python = match.group(1).replace("&&", " and ").replace("||", " or ")
        # The expression is the workflow's own text, read by a test: no builtins, and only the context `github`.
        result = eval(python, {"__builtins__": {}}, {"github": SimpleNamespace(**github)})
        return str(result).lower() if isinstance(result, bool) else str(result)

    return re.sub(r"\$\{\{(.*?)\}\}", evaluate, value.strip().strip("\"'"))


class WorkflowTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.text = (self.stamp() / WORKFLOW).read_text()
        self.env, self.steps = read_workflow(self.text)

    def test_every_hosting_target_carries_the_workflow(self):
        for hosting in support.choice_values("blog_hosting"):
            with self.subTest(hosting=hosting):
                self.assertTrue((self.stamp(hosting, blog_hosting=hosting) / WORKFLOW).is_file())

    def test_runs_on_every_pull_request_and_on_pushes_to_main(self):
        on = re.search(r"^on:\n((?:  .*\n)*)", self.text, re.M).group(1)
        self.assertRegex(on, r"(?m)^  pull_request:\s*$")
        self.assertIn("  push:\n    branches: [main]\n", on)

    def test_needs_no_secret_and_may_only_read_the_repository(self):
        self.assertNotIn("secrets.", self.text)
        self.assertRegex(self.text, r"(?m)^permissions:\n  contents: read\n\n")

    def concurrency(self, **github) -> tuple[str, str]:
        """Return the workflow's concurrency group and cancel-in-progress for a run whose `github` context is `github`."""
        block = re.search(r"^concurrency:\n((?:  .*\n)*)", self.text, re.M).group(1)
        keys = {key: value.strip() for key, value in re.findall(r"^  ([\w-]+):(.*)$", block, re.M)}
        return expand(keys["group"], github), expand(keys["cancel-in-progress"], github)

    def test_a_new_run_of_a_pull_request_cancels_its_earlier_run(self):
        first = self.concurrency(event_name="pull_request", ref="refs/pull/7/merge", run_id="1")
        second = self.concurrency(event_name="pull_request", ref="refs/pull/7/merge", run_id="2")
        other = self.concurrency(event_name="pull_request", ref="refs/pull/8/merge", run_id="3")
        self.assertEqual(first[0], second[0])
        self.assertEqual(second[1], "true")
        self.assertNotEqual(first[0], other[0])

    def test_each_push_to_main_keeps_its_own_run(self):
        # A run waiting in a group is cancelled by the next one, whatever cancel-in-progress says: two pushes share no group.
        first = self.concurrency(event_name="push", ref="refs/heads/main", run_id="1")
        second = self.concurrency(event_name="push", ref="refs/heads/main", run_id="2")
        pull_request = self.concurrency(event_name="pull_request", ref="refs/pull/7/merge", run_id="3")
        self.assertNotEqual(first[0], second[0])
        self.assertNotEqual(first[0], pull_request[0])
        self.assertEqual(first[1], "false")

    def test_deploys_nothing(self):
        self.assertNotRegex(self.text.lower(), r"deploy|netlify-cli|gh-pages|upload-pages-artifact")

    def test_builds_with_the_versions_that_netlify_toml_pins(self):
        pinned = tomllib.loads((support.TEMPLATE / "netlify.toml").read_text())["build"]["environment"]
        for key in ["HUGO_VERSION", "GO_VERSION", "NODE_VERSION"]:
            with self.subTest(key=key):
                self.assertEqual(self.env[key], pinned[key])
        self.assertIn("go-version: ${{ env.GO_VERSION }}", self.text)
        self.assertIn("node-version: ${{ env.NODE_VERSION }}", self.text)

    def test_runs_npm_ci_the_tests_the_build_and_the_tests_of_the_build_in_that_order(self):
        names = [step.name for step in self.steps if step.run]
        order = [STEP_INSTALL, STEP_TEST, STEP_BUILD, STEP_BUILD_TESTS]
        self.assertEqual([name for name in names if name in order], order)
        runs = {step.name: step.run for step in self.steps}
        self.assertIn("npm ci", runs[STEP_INSTALL])
        self.assertIn("npm test", runs[STEP_TEST])
        self.assertIn("npm run build", runs[STEP_BUILD])

    def test_each_run_step_names_shell_bash(self):
        # GitHub runs a step that names `shell: bash` with -o pipefail, as stamp_ci.py does; its default shell runs without it.
        runs = [step for step in self.steps if step.run is not None]
        self.assertNotEqual(runs, [])
        self.assertEqual([step.name for step in runs if step.shell != "bash"], [])

    def test_installs_go_and_node_and_hugo_before_the_packages(self):
        names = [step.uses or step.name for step in self.steps]
        install = names.index(STEP_INSTALL)
        for tool in ["actions/setup-go@", "actions/setup-node@", "Install the pinned Hugo"]:
            with self.subTest(tool=tool):
                self.assertLess(next(i for i, name in enumerate(names) if name.startswith(tool)), install)


class CoexistenceTest(support.StampTestCase, unittest.TestCase):
    def test_no_file_name_in_common_with_an_agentic_stamp(self):
        agentic = {path.name for path in AGENTIC_WORKFLOWS.iterdir()}
        self.assertNotIn(WORKFLOW.name, agentic)

    def test_no_check_name_in_common_with_an_agentic_stamp_or_the_stamps_other_workflows(self):
        stamp = self.stamp()
        ours = check_names((stamp / WORKFLOW).read_text())
        others = [path for path in (stamp / WORKFLOW.parent).glob("*.y*ml") if path.name != WORKFLOW.name]
        theirs = {name for path in [*AGENTIC_WORKFLOWS.glob("*.y*ml"), *others] for name in check_names(path.read_text())}
        self.assertNotEqual(ours, [])
        self.assertEqual(set(ours) & theirs, set())


class ReadWorkflowTest(unittest.TestCase):
    WORKFLOW = """\
name: X
env:
  A: "1"
  B: two
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@abc # v6
      - uses: actions/setup-go@def
        with:
          go-version: ${{ env.A }}
      - name: One line
        shell: bash
        run: echo one
      - name: Block
        shell: bash
        run: |
          echo a
            echo b

          echo c
"""

    def test_reads_the_env_and_the_steps_in_order(self):
        env, steps = read_workflow(self.WORKFLOW)
        self.assertEqual(env, {"A": "1", "B": "two"})
        self.assertEqual([(step.uses, step.run) for step in steps[:2]], [("actions/checkout@abc", None), ("actions/setup-go@def", None)])
        self.assertEqual((steps[2].name, steps[2].run, steps[2].shell), ("One line", "echo one", "bash"))
        self.assertEqual((steps[3].name, steps[3].run), ("Block", "echo a\n  echo b\n\necho c\n"))

    def test_a_workflow_without_env_has_an_empty_env(self):
        env, _ = read_workflow(self.WORKFLOW.replace('env:\n  A: "1"\n  B: two\n', ""))
        self.assertEqual(env, {})

    def test_refuses_an_expression_in_a_run_script(self):
        with self.assertRaisesRegex(WorkflowError, r"Block.*\$\{\{"):
            read_workflow(self.WORKFLOW.replace("echo c", "echo ${{ env.A }}"))

    def test_refuses_a_step_key_it_does_not_run(self):
        for key in ["if: always()", "shell: sh", "working-directory: x", "env:\n          C: d"]:
            with self.subTest(key=key), self.assertRaisesRegex(WorkflowError, key.split(":")[0]):
                read_workflow(self.WORKFLOW.replace("        run: echo one", f"        {key}\n        run: echo one"))

    def test_refuses_a_run_step_that_names_no_shell(self):
        with self.assertRaisesRegex(WorkflowError, r"step=One line: .*shell: bash"):
            read_workflow(self.WORKFLOW.replace("        shell: bash\n        run: echo one", "        run: echo one"))

    def test_reads_a_job_with_a_name(self):
        _, steps = read_workflow(self.WORKFLOW.replace("    runs-on:", '    name: "a check"\n    runs-on:'))
        self.assertEqual(len(steps), 4)

    def test_refuses_a_job_key_it_does_not_honour(self):
        for key in [
            "continue-on-error: true",
            "if: github.event_name == 'push'",
            "env:\n      C: d",
            "defaults:\n      run:\n        shell: sh",
            "timeout-minutes: 1",
            "strategy:\n      matrix:\n        a: [1, 2]",
        ]:
            with self.subTest(key=key), self.assertRaisesRegex(WorkflowError, rf"job build .*{key.split(':')[0]}"):
                read_workflow(self.WORKFLOW.replace("    runs-on:", f"    {key}\n    runs-on:"))

    def test_refuses_a_workflow_key_it_does_not_honour(self):
        for key in ["defaults:\n  run:\n    shell: sh"]:
            with self.subTest(key=key), self.assertRaisesRegex(WorkflowError, rf"workflow .*{key.split(':')[0]}"):
                read_workflow(self.WORKFLOW.replace("jobs:\n", f"{key}\njobs:\n"))

    def test_reads_the_top_level_keys_it_honours_or_that_leave_a_run_as_it_is(self):
        head = "on:\n  pull_request:\npermissions:\n  contents: read\nconcurrency:\n  group: x\n  cancel-in-progress: true\n"
        _, steps = read_workflow(self.WORKFLOW.replace("jobs:\n", f"{head}jobs:\n"))
        self.assertEqual(len(steps), 4)

    def test_refuses_a_workflow_of_two_jobs(self):
        with self.assertRaisesRegex(WorkflowError, "build, other"):
            read_workflow(self.WORKFLOW + "  other:\n    runs-on: x\n    steps:\n      - run: echo\n")

    def test_refuses_a_workflow_without_steps(self):
        with self.assertRaisesRegex(WorkflowError, "steps"):
            read_workflow("jobs:\n  build:\n    runs-on: x\n")

    def test_refuses_a_job_in_which_it_finds_no_step(self):
        # Dashes at the indent of `steps:` are valid YAML that this reader does not read; an empty list has no step to run.
        for steps in ["    steps:\n    - name: A\n      run: echo a\n", "    steps: []\n", "    steps:\n"]:
            with self.subTest(steps=steps), self.assertRaisesRegex(WorkflowError, "job build has no step"):
                read_workflow(f"jobs:\n  build:\n    runs-on: x\n{steps}")


class RunStepsTest(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.stamp = self.work / "stamp"
        self.stamp.mkdir()
        self.log = self.stamp / "log"

    def run_workflow(self, steps: str, env: str = "") -> None:
        workflow = self.work / "ci.yml"
        workflow.write_text(f"name: X\n{env}jobs:\n  build:\n    runs-on: x\n    steps:\n{steps}")
        run_steps(self.stamp, workflow, self.work / "runner")

    def test_runs_each_run_step_in_the_stamp_with_the_workflows_env_and_skips_the_actions(self):
        self.run_workflow(
            "      - uses: actions/checkout@abc\n"
            "      - name: A\n        shell: bash\n        run: echo \"a $V $(pwd)\" >> log\n"
            "      - name: B\n        shell: bash\n        run: echo b >> log\n",
            env="env:\n  V: \"1.2\"\n",
        )
        self.assertEqual(self.log.read_text(), f"a 1.2 {self.stamp.resolve()}\nb\n")

    def test_a_path_that_a_step_adds_to_github_path_comes_first_for_the_later_steps(self):
        self.run_workflow(
            "      - name: Add\n        shell: bash\n        run: |\n          mkdir -p \"$RUNNER_TEMP/bin\"\n"
            "          printf '#!/bin/sh\\necho tool\\n' > \"$RUNNER_TEMP/bin/tool\"\n"
            "          chmod +x \"$RUNNER_TEMP/bin/tool\"\n          echo \"$RUNNER_TEMP/bin\" >> \"$GITHUB_PATH\"\n"
            "      - name: Use\n        shell: bash\n        run: tool >> log\n"
        )
        self.assertEqual(self.log.read_text(), "tool\n")

    def test_a_failing_line_fails_the_step_and_stops_the_later_steps(self):
        with self.assertRaisesRegex(StepError, r"step=Fail .*exit=3"):
            self.run_workflow(
                "      - name: Fail\n        shell: bash\n        run: |\n          (exit 3)\n          echo after >> log\n"
                "      - name: Later\n        shell: bash\n        run: echo later >> log\n"
            )
        self.assertFalse(self.log.exists())

    def test_a_failing_command_in_a_pipe_fails_the_step(self):
        with self.assertRaisesRegex(StepError, "step=Pipe"):
            self.run_workflow("      - name: Pipe\n        shell: bash\n        run: false | cat\n")


class StampRunTest(support.StampTestCase, unittest.TestCase):
    """The workflow's steps, run on a stamp, pass on a clean stamp and fail on a failing test, build or link check."""

    def run_ci(self, prepare=None, name="stamp", **answers) -> subprocess.CompletedProcess:
        """Render a stamp named `name` with `answers`, call `prepare` with it, and run its workflow's steps; return the run's process."""
        stamp = self.stamp(name, **answers)
        if prepare:
            prepare(stamp)
        command = [sys.executable, str(SCRIPT), str(stamp), "--work", str(self.work / f"runner-{name}")]
        return subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=os.environ)

    def assert_fails_at(self, result: subprocess.CompletedProcess, step: str):
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn(f"step={step} ", result.stderr, output[-4000:])

    def test_a_clean_stamp_passes(self):
        for hosting in support.choice_values("blog_hosting"):
            with self.subTest(hosting=hosting):
                result = self.run_ci(name=hosting, blog_hosting=hosting)
                self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-4000:])
                self.assertIn(f"== step: {STEP_BUILD_TESTS}", result.stdout)

    def test_a_failing_test_fails_the_check(self):
        def add_test(stamp):
            (stamp / "tests" / "failing.test.ts").write_text(
                "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n\n"
                "test('fails', () => {\n  assert.equal(1, 2);\n});\n"
            )

        self.assert_fails_at(self.run_ci(add_test), STEP_TEST)

    def test_a_failing_build_fails_the_check(self):
        def add_page(stamp):
            (stamp / "content" / "broken.md").write_text("---\ntitle: Broken\n---\n\n{{< no-such-shortcode >}}\n")

        self.assert_fails_at(self.run_ci(add_page), STEP_BUILD)

    def test_a_failing_link_check_fails_the_check(self):
        # A second post with the ID of an example post: Hugo builds it, and validate-build refuses the build.
        def add_copy(stamp):
            source = next((stamp / "content" / "posts").glob("example-post-part-one*"))
            copy = stamp / "content" / "posts" / "copied-post"
            copy.mkdir()
            (copy / "index.md").write_text((source / "index.md").read_text())

        result = self.run_ci(add_copy)
        self.assert_fails_at(result, STEP_BUILD)
        self.assertIn("validate-build", result.stdout + result.stderr)
        self.assertTrue((self.work / "stamp" / "public" / "purls.json").is_file(), "Hugo did not finish the build")

    def test_a_failing_test_of_the_build_fails_the_check(self):
        def add_test(stamp):
            (stamp / "tests" / "build").mkdir()
            (stamp / "tests" / "build" / "home.test.ts").write_text(
                "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\nimport { existsSync } from 'node:fs';\n\n"
                "test('the build has a page it lacks', () => {\n  assert.ok(existsSync('public/index.html'));\n"
                "  assert.ok(existsSync('public/no-such-page/index.html'));\n});\n"
            )

        self.assert_fails_at(self.run_ci(add_test), STEP_BUILD_TESTS)


if __name__ == "__main__":
    unittest.main()

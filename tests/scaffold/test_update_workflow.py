"""A stamp carries a workflow that opens a pull request with the update to each new release of the scaffold (#10)."""

import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

import support
from test_ci import job
from test_release import RELEASED

UPDATE_WORKFLOW = ".github/workflows/blog-scaffold-update.yml"

# Stands in for pipx install <package>==<version>: like pipx, it leaves an environment that its home holds as it is.
# The command it installs prints the version.
STUB_PIPX = """\
#!/usr/bin/env bash
set -euo pipefail
[ "$1" = install ]
package="${2%%==*}"
venv="${PIPX_HOME:-$HOME/.local/share/pipx}/venvs/$package"
bin="${PIPX_BIN_DIR:-$HOME/.local/bin}"
if [ -d "$venv" ]; then
  echo "'$package' already seems to be installed. Not modifying existing installation in '$venv'."
  exit 0
fi
mkdir -p "$venv" "$bin"
printf '#!/bin/sh\\necho "%s"\\n' "${2#*==}" > "$bin/$package"
chmod +x "$bin/$package"
"""


def step(job_text: str, name: str) -> tuple[dict[str, str], str]:
    """Return the env mapping and the script of the step `name` of a job.

    Reads env as plain `KEY: value` lines, and run as one line or as a literal block.
    Errors:
        AssertionError naming the step when the job has none of that name, or it runs no script.
    """
    found = re.search(rf"^      - name: {re.escape(name)}\n((?:        .*\n|\n)*)", job_text, re.M)
    if not found:
        raise AssertionError(f"The job has no step {name}")
    env = re.search(r"^        env:\n((?:          .*\n)*)", found.group(1), re.M)
    run = re.search(r"^        run: (?:\|\n((?:          .*\n|\n)*)|(.+)\n)", found.group(1), re.M)
    if not run:
        raise AssertionError(f"The step {name} runs no script")
    variables = dict(re.findall(r"^ +(\w+): (.*)$", env.group(1), re.M)) if env else {}
    return variables, textwrap.dedent(run.group(1) or run.group(2))


class StampTest(support.StampTestCase, unittest.TestCase):
    def test_a_stamp_carries_the_update_workflow_on_each_hosting_target(self):
        for hosting in support.choice_values("blog_hosting"):
            with self.subTest(hosting=hosting):
                self.assertTrue((self.stamp(hosting, blog_hosting=hosting) / UPDATE_WORKFLOW).is_file())


class UpdateWorkflowTest(unittest.TestCase):
    def setUp(self):
        # The template of the workflow: its runs-on is the answer to blog_actions_runner (#35).
        self.workflow = (support.TEMPLATE / f"{UPDATE_WORKFLOW}.jinja").read_text()
        self.update = job(self.workflow, "update")

    def test_runs_when_the_release_job_dispatches_weekly_and_by_hand(self):
        on = re.search(r"^on:\n((?:  .*\n|\n)*)", self.workflow, re.M).group(1)
        self.assertIn(f"repository_dispatch:\n    types: [{RELEASED}]", on)
        self.assertIn("schedule:", on)
        self.assertIn("workflow_dispatch:", on)

    def test_updates_with_the_answers_file_of_the_scaffold(self):
        self.assertRegex(support.COPIER_YML.read_text(), rf"(?m)^_answers_file: {re.escape(support.ANSWERS_FILE)}$")
        self.assertIn(f"answers={support.ANSWERS_FILE}", self.update)
        self.assertIn('copier update --defaults --answers-file "$answers"', self.update)

    def test_installs_the_copier_that_the_scaffold_pins(self):
        pinned = (support.ROOT / "scripts" / "scaffold" / "copier-version").read_text().strip()
        self.assertIn(f'pipx install "copier=={pinned}"', self.update)

    def test_opens_a_pull_request_from_a_branch_of_the_release(self):
        self.assertIn('branch="chore/blog-scaffold-update-$NEW"', self.update)
        self.assertIn('git push origin "$branch"', self.update)
        self.assertIn('gh pr create --head "$branch"', self.update)

    def test_skips_a_release_whose_branch_exists(self):
        self.assertIn('git ls-remote --exit-code --heads origin "$branch"', self.update)

    def test_may_push_the_branch_and_open_the_pull_request(self):
        self.assertRegex(self.workflow, r"(?m)^permissions:\n  contents: write\n  pull-requests: write\n")


class InstallCopierTest(unittest.TestCase):
    """The install step on a self-hosted runner, whose home directory outlives the job (#60)."""

    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.home = self.work / "home"
        self.temp = self.work / "temp"
        self.github_path = self.work / "github-path"
        stubs = self.work / "stubs"
        for directory in (self.home, self.temp, stubs):
            directory.mkdir()
        self.github_path.touch()
        (stubs / "pipx").write_text(STUB_PIPX)
        (stubs / "pipx").chmod(0o755)
        self.env = {
            "HOME": str(self.home),
            "PATH": f"{stubs}{os.pathsep}{os.defpath}",
            "RUNNER_TEMP": str(self.temp),
            "GITHUB_PATH": str(self.github_path),
        }

    @unittest.expectedFailure
    def test_installs_the_pinned_copier_beside_the_one_in_the_home_of_the_runner(self):
        subprocess.run(["pipx", "install", "copier==1.0.0"], env=self.env, check=True, capture_output=True, text=True)
        workflow = (support.TEMPLATE / f"{UPDATE_WORKFLOW}.jinja").read_text()
        variables, script = step(job(workflow, "update"), "Install the pinned Copier")
        variables = {name: value.replace("${{ runner.temp }}", str(self.temp)) for name, value in variables.items()}

        subprocess.run(["bash", "-e", "-c", script], env={**self.env, **variables}, check=True, capture_output=True, text=True)

        added = self.github_path.read_text().splitlines()
        self.assertEqual(len(added), 1, f"GITHUB_PATH holds {added}")
        self.assertTrue(Path(added[0]).is_relative_to(self.temp), added[0])
        pinned = (support.ROOT / "scripts" / "scaffold" / "copier-version").read_text().strip()
        installed = subprocess.run([Path(added[0]) / "copier"], check=True, capture_output=True, text=True)
        self.assertEqual(installed.stdout.strip(), pinned)


if __name__ == "__main__":
    unittest.main()

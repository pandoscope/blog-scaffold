"""CI checks each answer set, and an update from the previous release, on every pull request (#10)."""

import re
import unittest

import support

WORKFLOW = support.ROOT / ".github" / "workflows" / "scaffold.yml"


def job(workflow: str, name: str) -> str:
    """Return the lines of the job `name` of `workflow`, up to the next job.

    Errors:
        AssertionError naming the job when the workflow has none of that name.
    """
    match = re.search(rf"^  {name}:\n((?:(?:    .*)?\n)*)", workflow, re.M)
    if not match:
        raise AssertionError(f"{WORKFLOW.name} has no job {name}")
    return match.group(1)


class AnswerSetJobTest(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text()

    def test_pull_requests_run_the_workflow(self):
        self.assertRegex(self.workflow, re.compile(r"^on:\n(  .*\n)*  pull_request:", re.M))

    def test_the_matrix_is_the_answer_sets_of_the_directory(self):
        listing = job(self.workflow, "answer-sets")
        self.assertIn("scripts/scaffold/answer-sets", listing)
        check = job(self.workflow, "answer-set")
        self.assertIn("needs: answer-sets", check)
        self.assertIn("answer_set: ${{ fromJSON(needs.answer-sets.outputs.names) }}", check)
        self.assertIn("fail-fast: false", check)

    def test_checks_the_answer_set_of_the_matrix(self):
        check = job(self.workflow, "answer-set")
        self.assertIn("python3 scripts/scaffold/check_answer_set.py scripts/scaffold/answer-sets/${{ matrix.answer_set }}", check)

    def test_installs_the_pinned_tools_before_the_check(self):
        check = job(self.workflow, "answer-set")
        run = check.index("check_answer_set.py")
        for install in ["actions/setup-go@", "actions/setup-node@", "scripts/reference/install-hugo.sh", "scripts/scaffold/copier-version"]:
            with self.subTest(install=install):
                self.assertIn(install, check)
                self.assertLess(check.index(install), run)
        self.assertIn("HUGO: ${{ runner.temp }}/hugo/hugo", check)


class UpdateJobTest(unittest.TestCase):
    def setUp(self):
        self.update = job(WORKFLOW.read_text(), "update")

    def test_checks_out_the_history_with_its_tags(self):
        self.assertRegex(self.update, r"actions/checkout@\S+.*\n\s+with:\n\s+fetch-depth: 0\n")

    def test_checks_the_update_with_the_base_of_the_change_as_the_fallback(self):
        self.assertIn(
            'python3 scripts/scaffold/check_update.py --fallback-ref "${{ github.event.pull_request.base.sha || github.event.before }}"',
            self.update,
        )

    def test_installs_the_pinned_copier_before_the_check(self):
        install = self.update.index("scripts/scaffold/copier-version")
        self.assertLess(install, self.update.index("check_update.py"))


if __name__ == "__main__":
    unittest.main()

"""CI checks each answer set on every pull request (#10)."""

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


if __name__ == "__main__":
    unittest.main()

"""A stamp carries a workflow that opens a pull request with the update to each new release of the scaffold (#10)."""

import re
import unittest

import support
from test_ci import job
from test_release import RELEASED

UPDATE_WORKFLOW = ".github/workflows/blog-scaffold-update.yml"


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


if __name__ == "__main__":
    unittest.main()

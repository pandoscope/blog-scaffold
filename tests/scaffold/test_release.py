"""Each merge to main that brings a feature or a fix is released as a tag v*, and the stamped repositories hear of it (#10)."""

import json
import re
import unittest

import support
from test_ci import job

WORKFLOW = support.ROOT / ".github" / "workflows" / "release.yml"
RELEASERC = support.ROOT / ".releaserc.json"

# The event the release job dispatches and the update workflow of a stamp listens for.
RELEASED = "blog-scaffold-released"


class ReleaseConfigTest(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(RELEASERC.read_text())

    def test_releases_from_main(self):
        self.assertEqual(self.config["branches"], ["main"])

    def test_tags_a_release_v_and_its_version_as_the_update_check_reads_it(self):
        self.assertEqual(self.config["tagFormat"], "v${version}")
        self.assertIn('"--list", "v*"', (support.ROOT / "scripts" / "scaffold" / "check_update.py").read_text())


class ReleaseWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text()
        self.release = job(self.workflow, "release")

    def test_runs_on_each_push_to_main(self):
        self.assertRegex(self.workflow, re.compile(r"^on:\n  push:\n    branches:\n      - main\n", re.M))

    def test_runs_semantic_release_on_the_history_with_its_tags(self):
        self.assertRegex(self.release, r"fetch-depth: 0\n")
        self.assertIn("npx --yes semantic-release@", self.release)
        self.assertIn("contents: write", self.release)

    def test_tells_each_repository_with_the_answers_file_of_a_stamp(self):
        self.assertIn(f"contents/{support.ANSWERS_FILE}", self.release)
        self.assertIn(f"event_type={RELEASED}", self.release)
        self.assertLess(self.release.index("semantic-release@"), self.release.index(f"event_type={RELEASED}"))


if __name__ == "__main__":
    unittest.main()

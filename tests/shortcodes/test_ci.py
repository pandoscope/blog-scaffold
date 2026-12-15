"""CI runs these tests against the example site, built with the pinned Hugo (#4)."""

import re
import unittest

import support

WORKFLOW = support.ROOT / ".github" / "workflows" / "shortcodes.yml"


class ContinuousIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text()

    def test_pull_requests_run_the_tests(self):
        self.assertRegex(self.workflow, re.compile(r"^on:\n(  .*\n)*  pull_request:", re.M))
        self.assertIn("python3 -m unittest discover -s tests/shortcodes", self.workflow)

    def test_installs_the_pinned_hugo_before_the_tests(self):
        install = self.workflow.index("scripts/reference/install-hugo.sh")
        self.assertLess(install, self.workflow.index("discover -s tests/shortcodes"))
        self.assertIn("HUGO: ${{ runner.temp }}/hugo/hugo", self.workflow)


if __name__ == "__main__":
    unittest.main()

"""The check of an answer set renders it, builds the stamp and runs the tests on the stamp (#10).

npm is a fake that records its calls, so the check needs Copier and the pinned Hugo ($HUGO) but no network.
"""

import json
import os
import subprocess
import sys
import unittest

import support
from build import find_hugo

SCRIPT = support.ROOT / "scripts" / "scaffold" / "check_answer_set.py"
ANSWER_SET = support.ROOT / "scripts" / "scaffold" / "answer-sets" / "static-publications.json"

# Records each call, and on `npm run build` removes the file of the stamp that $FAKE_NPM_REMOVE names;
# exits 1 when its arguments are $FAKE_NPM_FAIL.
FAKE_NPM = """\
#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_NPM_LOG"], "a") as log:
    log.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(), "path": os.environ["PATH"]}) + "\\n")
if sys.argv[1:] == ["run", "build"] and os.environ.get("FAKE_NPM_REMOVE"):
    os.remove(os.environ["FAKE_NPM_REMOVE"])
sys.exit(1 if " ".join(sys.argv[1:]) == os.environ.get("FAKE_NPM_FAIL") else 0)
"""


class CheckAnswerSetTest(support.StampTestCase, unittest.TestCase):
    def check(self, fail: str = "", remove: str = "") -> tuple[subprocess.CompletedProcess, list[dict]]:
        """Check ANSWER_SET with the fake npm; return the check's process and the calls of npm."""
        npm = self.work / "npm"
        npm.write_text(FAKE_NPM)
        npm.chmod(0o755)
        log = self.work / "npm.log"
        env = {**os.environ, "NPM": str(npm), "FAKE_NPM_LOG": str(log), "FAKE_NPM_FAIL": fail, "FAKE_NPM_REMOVE": remove}
        command = [sys.executable, str(SCRIPT), str(ANSWER_SET), "--work", str(self.work / "check")]
        result = subprocess.run(command, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return result, calls

    @property
    def stamp(self):
        return self.work / "check" / "stamp"

    def test_renders_the_answer_set_and_runs_npm_ci_npm_test_and_npm_run_build_in_the_stamp(self):
        result, calls = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("blog_sections:\n- publications", (self.stamp / support.ANSWERS_FILE).read_text())
        self.assertEqual([call["args"] for call in calls], [["ci", "--no-audit", "--no-fund"], ["test"], ["run", "build"]])
        self.assertEqual({call["cwd"] for call in calls}, {str(self.stamp)})

    def test_builds_with_the_pinned_hugo_first_on_the_path(self):
        _, calls = self.check()
        self.assertNotEqual(calls, [])
        self.assertEqual(calls[-1]["path"].split(os.pathsep)[0], os.path.dirname(find_hugo(None)))

    def test_a_failing_npm_test_stops_the_check_before_the_build_naming_the_step_and_the_answer_set(self):
        result, calls = self.check(fail="test")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(["run", "build"], [call["args"] for call in calls])
        self.assertIn("npm test", result.stderr)
        self.assertIn(str(ANSWER_SET), result.stderr)

    def test_the_tests_of_the_shortcodes_read_the_layouts_of_the_stamp(self):
        result, _ = self.check(remove=str(self.stamp / "layouts" / "_shortcodes" / "citation.html"))
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("the tests of the citation shortcodes (#4)", result.stderr)

    def test_the_tests_of_the_link_hook_read_the_layouts_of_the_stamp(self):
        result, _ = self.check(remove=str(self.stamp / "layouts" / "_markup" / "render-link.html"))
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("the tests of the link hook (#8)", result.stderr)


class BuildScriptTest(unittest.TestCase):
    def test_npm_run_build_of_a_stamp_runs_the_link_validation_after_hugo(self):
        build = json.loads((support.TEMPLATE / "package.json").read_text())["scripts"]["build"]
        self.assertRegex(build, r"\bhugo\b.*&& npm run validate-build\b")


if __name__ == "__main__":
    unittest.main()

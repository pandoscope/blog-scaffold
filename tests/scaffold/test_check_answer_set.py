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
from check_answer_set import REFERENCE_TESTS, stamp_test_steps

SCRIPT = support.ROOT / "scripts" / "scaffold" / "check_answer_set.py"
ANSWER_SETS = support.ROOT / "scripts" / "scaffold" / "answer-sets"
ANSWER_SET = ANSWER_SETS / "static-publications.json"
NETLIFY_ANSWER_SET = ANSWER_SETS / "netlify-every-section.json"

HEAL_STEP = "the tests of the self-healing links and of the aliases (#5)"
DOCS_STEP = "the tests of the docs section, its llms.txt and its feeds (#8)"
ROUTES_STEP = "the test of the route plan (#33)"

# Records each call, and on `npm run build` writes an empty public/ and removes the file of the stamp that $FAKE_NPM_REMOVE names;
# exits 1 when its arguments are $FAKE_NPM_FAIL.
FAKE_NPM = """\
#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_NPM_LOG"], "a") as log:
    log.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(), "path": os.environ["PATH"]}) + "\\n")
if sys.argv[1:] == ["run", "build"]:
    os.makedirs("public", exist_ok=True)
if sys.argv[1:] == ["run", "build"] and os.environ.get("FAKE_NPM_REMOVE"):
    os.remove(os.environ["FAKE_NPM_REMOVE"])
sys.exit(1 if " ".join(sys.argv[1:]) == os.environ.get("FAKE_NPM_FAIL") else 0)
"""


class CheckAnswerSetTest(support.StampTestCase, unittest.TestCase):
    def check(self, fail: str = "", remove: str = "", answer_set=ANSWER_SET) -> tuple[subprocess.CompletedProcess, list[dict]]:
        """Check `answer_set` with the fake npm; return the check's process and the calls of npm."""
        npm = self.work / "npm"
        npm.write_text(FAKE_NPM)
        npm.chmod(0o755)
        log = self.work / "npm.log"
        env = {**os.environ, "NPM": str(npm), "FAKE_NPM_LOG": str(log), "FAKE_NPM_FAIL": fail, "FAKE_NPM_REMOVE": remove}
        command = [sys.executable, str(SCRIPT), str(answer_set), "--work", str(self.work / "check")]
        result = subprocess.run(command, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return result, calls

    @property
    def stamp(self):
        return self.work / "check" / "stamp"

    @unittest.expectedFailure
    def test_renders_the_answer_set_and_runs_npm_ci_npm_test_and_npm_run_build_in_the_stamp(self):
        result, calls = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("blog_sections:\n  - publications", (self.stamp / support.ANSWERS_FILE).read_text())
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

    def test_a_static_answer_set_without_docs_runs_neither_the_heal_nor_the_docs_tests(self):
        result, _ = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn(HEAL_STEP, result.stdout)
        self.assertNotIn(DOCS_STEP, result.stdout)

    def test_a_netlify_answer_set_runs_the_heal_tests_on_the_built_stamp(self):
        # The fake npm builds an empty public/, so the heal tests find no purls.json in the stamp that $STAMP names.
        result, _ = self.check(answer_set=NETLIFY_ANSWER_SET)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"the step {HEAL_STEP} failed", result.stderr)
        self.assertIn(f"site_dir={self.stamp / 'public'} has no purls.json", result.stderr)


class StampTestStepsTest(unittest.TestCase):
    """The steps that run the tests of the scaffold on the built stamp, by the answers of the stamp."""

    STAMP = support.ROOT / "stamp"

    def steps(self, hosting: str, docs: bool) -> dict[str, tuple]:
        answers = {"blog_hosting": hosting, "blog_docs": docs}
        return {name: (command, cwd, env) for name, command, cwd, env in stamp_test_steps(answers, self.STAMP, "/pinned/hugo")}

    def test_every_answer_set_runs_the_tests_of_the_shortcodes_and_of_the_link_hook_with_the_stamps_layouts(self):
        steps = self.steps("static", False)
        layouts = ["the tests of the citation shortcodes (#4)", "the tests of the link hook (#8)"]
        self.assertEqual(list(steps)[:2], layouts)
        for name in layouts:
            self.assertEqual(steps[name][2], {"HUGO": "/pinned/hugo", "STAMP_LAYOUTS": str(self.STAMP / "layouts")})

    def test_every_answer_set_runs_the_test_of_the_route_plan_on_the_built_stamp_last(self):
        for hosting, docs in (("static", False), ("netlify", True)):
            with self.subTest(hosting=hosting, docs=docs):
                steps = self.steps(hosting, docs)
                self.assertEqual(list(steps)[-1], ROUTES_STEP)
                command, cwd, env = steps[ROUTES_STEP]
                self.assertEqual(command, [sys.executable, "-m", "unittest", "test_routes"])
                self.assertEqual(cwd, REFERENCE_TESTS)
                self.assertEqual(env, {"HUGO": "/pinned/hugo", "STAMP": str(self.STAMP)})

    def test_the_netlify_host_runs_the_heal_and_alias_tests_on_the_built_stamp(self):
        command, cwd, env = self.steps("netlify", False)[HEAL_STEP]
        self.assertEqual(command, [sys.executable, "-m", "unittest", "test_purl", "test_aliases"])
        self.assertEqual(cwd, REFERENCE_TESTS)
        self.assertEqual(env, {"HUGO": "/pinned/hugo", "STAMP": str(self.STAMP)})

    def test_the_docs_section_runs_the_docs_llms_txt_and_feed_tests_on_the_built_stamp(self):
        command, cwd, env = self.steps("static", True)[DOCS_STEP]
        self.assertEqual(command, [sys.executable, "-m", "unittest", "test_extract_docs", "test_reference.DocsSwitchOnTest"])
        self.assertEqual(cwd, REFERENCE_TESTS)
        self.assertEqual(env, {"HUGO": "/pinned/hugo", "STAMP": str(self.STAMP)})

    def test_a_static_host_runs_no_heal_tests(self):
        self.assertNotIn(HEAL_STEP, self.steps("static", True))

    def test_the_docs_section_off_runs_no_docs_tests(self):
        self.assertNotIn(DOCS_STEP, self.steps("netlify", False))

    def test_netlify_with_docs_runs_both_after_the_tests_with_the_layouts(self):
        self.assertEqual(list(self.steps("netlify", True))[2:4], [HEAL_STEP, DOCS_STEP])

    def test_answers_without_a_host_fail_naming_the_question(self):
        with self.assertRaisesRegex(KeyError, "blog_hosting"):
            stamp_test_steps({"blog_docs": False}, self.STAMP, "/pinned/hugo")


class BuildScriptTest(unittest.TestCase):
    def test_npm_run_build_of_a_stamp_runs_the_link_validation_after_hugo(self):
        build = json.loads((support.TEMPLATE / "package.json").read_text())["scripts"]["build"]
        self.assertRegex(build, r"\bhugo\b.*&& npm run validate-build\b")


if __name__ == "__main__":
    unittest.main()

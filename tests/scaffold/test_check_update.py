"""copier update from the previous release onto a stamped fixture leaves no conflict file (#10).

Each test makes a repository of the scaffold with releases of its own, so it needs Copier and git but no network.
"""

import os
import re
import subprocess
import sys
import unittest

import support

SCRIPT = support.ROOT / "scripts" / "scaffold" / "check_update.py"
GIT_IDENTITY = ["-c", "user.name=Test", "-c", "user.email=test@example.org"]


class CheckUpdateTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.repo = self.work / "scaffold"
        support.stage_scaffold(support.ROOT, self.repo)
        self.git("init", "--quiet", "--initial-branch", "main")
        self.commit("the first release")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.repo), *GIT_IDENTITY, *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    def commit(self, message: str) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "--allow-empty", "-m", message)

    def change(self, path: str, old: str | None = None, new: str = "") -> None:
        """Replace `old` with `new` in the file `path` of the scaffold, or append `new` when `old` is None; commit it."""
        file = self.repo / path
        text = file.read_text()
        file.write_text(text + new if old is None else text.replace(old, new))
        self.commit(f"change {path}")

    def check(self, *args: str) -> subprocess.CompletedProcess:
        command = [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--work", str(self.work / "check"), *args]
        return subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=os.environ)

    def test_an_update_that_changes_a_layout_leaves_no_conflict_file(self):
        self.git("tag", "v1.0.0")
        self.change("template/layouts/single.html", new="{{/* a change of the next release */}}\n")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("from v1.0.0", result.stdout)
        self.assertIn("no conflict file", result.stdout)

    def test_an_update_that_renders_a_page_the_blog_edited_fails_naming_the_conflict_file(self):
        self.git("tag", "v1.0.0")
        exclusion = """  - "{% if _copier_operation == 'update' %}content/_index.md{% endif %}"\n"""
        self.assertIn(exclusion, (self.repo / "copier.yml").read_text())
        self.change("copier.yml", exclusion, "")
        self.change("template/content/_index.md.jinja", new="A line of the next release.\n")
        result = self.check()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("content/_index.md", result.stderr)

    def test_updates_from_the_newest_release_before_the_head(self):
        self.git("tag", "v1.0.0")
        self.change("template/layouts/single.html", new="{{/* a change of v1.1.0 */}}\n")
        self.git("tag", "v1.1.0")
        self.change("template/layouts/single.html", new="{{/* a change of v1.2.0 */}}\n")
        self.git("tag", "v1.2.0")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("from v1.1.0", result.stdout)

    def test_with_no_release_updates_from_the_fallback_ref_and_warns(self):
        base = self.git("rev-parse", "HEAD")
        self.change("template/layouts/single.html", new="{{/* a change of the pull request */}}\n")
        result = self.check("--fallback-ref", base)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, rf"::warning::.*no release.*{base}")
        self.assertIn(f"from {base}", result.stdout)

    def test_with_no_release_and_no_fallback_ref_fails_naming_the_missing_release(self):
        result = self.check()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertRegex(result.stderr, re.compile(r"no release", re.I))
        self.assertIn(str(self.repo), result.stderr)


if __name__ == "__main__":
    unittest.main()

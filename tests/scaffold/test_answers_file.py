"""The answers file passes the yamllint configuration of the agentic template, in a new stamp and after an update (#34)."""

import json
import subprocess
import unittest

import support
from check_update import git

# The configuration that the agentic template stamps into a repository, this one included.
YAMLLINT_CONFIG = support.ROOT / ".yamllint.yaml"

# A description that YAML wraps onto a second line, and two docs sources, one of them with the optional weight.
ANSWERS = {
    "blog_description": "Notes: what we build, how it's built, and why it is built this way, " * 3,
    "blog_docs": True,
    "blog_docs_sources": [
        {"name": "tool", "title": "Tool: the docs", "repo_url": "https://github.com/acme/tool", "branch": "main", "dir": "docs", "weight": 10},
        {"name": "other", "title": "Other", "repo_url": "https://github.com/acme/other", "branch": "main", "dir": "docs"},
    ],
}


class AnswersFileTestCase(support.StampTestCase):
    """A mixin with the check of an answers file."""

    def assert_yamllint_passes(self, blog):
        """Fail with yamllint's findings on the answers file of `blog`; FileNotFoundError when yamllint is not on PATH."""
        command = ["yamllint", "--strict", "-c", str(YAMLLINT_CONFIG), support.ANSWERS_FILE]
        result = subprocess.run(command, cwd=blog, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, f"{result.stdout}{result.stderr}{(blog / support.ANSWERS_FILE).read_text()}")


class NewStampTest(AnswersFileTestCase, unittest.TestCase):
    @unittest.expectedFailure
    def test_yamllint_passes_the_answers_file_with_list_answers(self):
        self.assert_yamllint_passes(self.stamp(**ANSWERS))


class UpdateTest(AnswersFileTestCase, unittest.TestCase):
    """A blog stamped while the scaffold indented its answers by four spaces is updated to the scaffold of this checkout."""

    ANSWERS_TEMPLATE = "template/{{ _copier_conf.answers_file }}.jinja"
    FOUR_SPACES = "# Changes here will be overwritten by Copier; NEVER EDIT MANUALLY\n{{ _copier_answers|to_nice_yaml -}}\n"
    PARAMS = "config/_default/params.yaml"

    def setUp(self):
        super().setUp()
        source = self.work / "scaffold"
        support.stage_scaffold(support.ROOT, source)
        answers_template = source / self.ANSWERS_TEMPLATE
        current = answers_template.read_text()
        answers_template.write_text(self.FOUR_SPACES)
        git(source, "init", "--quiet")
        self.commit(source, "v1")
        git(source, "tag", "v1")
        answers_template.write_text(current)
        self.commit(source, "v2")
        git(source, "tag", "v2")
        self.blog = self.work / "blog"
        data = self.work / "answers.json"
        data.write_text(json.dumps({**support.REQUIRED, **ANSWERS}))
        self.run_copier("copy", "--defaults", "--quiet", "--vcs-ref", "v1", "--data-file", str(data), str(source), str(self.blog))
        git(self.blog, "init", "--quiet")
        self.commit(self.blog, "stamp")

    def commit(self, repo, message):
        git(repo, "add", "--all")
        git(repo, "commit", "--quiet", "--allow-empty", "-m", message)

    def run_copier(self, *args, cwd=None):
        result = support.copier_run(*args, cwd=cwd)
        self.assertEqual(result.returncode, 0, f"copier {args} failed:\n{result.stdout}{result.stderr}")

    @unittest.expectedFailure
    def test_an_update_keeps_the_answers_and_writes_them_as_yamllint_wants(self):
        self.assertIn("\n-   branch: main\n    dir: docs\n", (self.blog / support.ANSWERS_FILE).read_text())
        params = (self.blog / self.PARAMS).read_text()
        self.assertIn("https://github.com/acme/other", params)
        self.run_copier("update", "--defaults", "--quiet", "--vcs-ref", "v2", "--answers-file", support.ANSWERS_FILE, cwd=self.blog)
        self.assertIn("_commit: v2\n", (self.blog / support.ANSWERS_FILE).read_text())
        # The parameters hold the docs sources and the description, the answers that the old file wrote over several lines.
        self.assertEqual((self.blog / self.PARAMS).read_text(), params)
        self.assert_yamllint_passes(self.blog)


if __name__ == "__main__":
    unittest.main()

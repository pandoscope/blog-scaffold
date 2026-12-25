"""The answers file of a stamp passes the yamllint configuration of the agentic template (#34)."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support

# The configuration that pandoscope/agentic-engineering-template stamps into a repository, this one included,
# so it is the one that judges the answers file of a blog that carries both stamps.
YAMLLINT_CONFIG = support.ROOT / ".yamllint.yaml"

# Two docs sources, one with the optional weight.
DOCS_SOURCES = [
    {"name": "tool", "title": "Tool", "repo_url": "https://github.com/acme/tool", "branch": "main", "dir": "docs"},
    {"name": "lib", "title": "Lib", "repo_url": "https://github.com/acme/lib", "branch": "trunk", "dir": "handbook", "weight": 20},
]


# The answers template before #34, which wrote each list at the margin, a mapping's hyphen followed by three spaces.
OLD_ANSWERS_TEMPLATE = "# Changes here will be overwritten by Copier; NEVER EDIT MANUALLY\n{{ _copier_answers|to_nice_yaml -}}\n"


def yamllint(path: Path) -> subprocess.CompletedProcess:
    """Lint `path` with `yamllint --strict` and YAMLLINT_CONFIG; return the finished process, whatever its exit code.

    Errors:
        AssertionError when no yamllint is on PATH.
    """
    found = shutil.which("yamllint")
    if found is None:
        raise AssertionError(
            "yamllint not found on PATH. Install the version that the yamllint hook of .pre-commit-config.yaml pins, "
            "e.g. pipx install yamllint"
        )
    return subprocess.run([found, "--strict", "-c", str(YAMLLINT_CONFIG), str(path)], capture_output=True, text=True)


def assert_passes_yamllint(test: unittest.TestCase, path: Path):
    """Fail `test` with the findings of yamllint when `path` does not pass it."""
    result = yamllint(path)
    test.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class AnswersFileYamllintTest(support.StampTestCase, unittest.TestCase):
    @unittest.expectedFailure
    def test_a_stamp_with_docs_sources_and_sections_passes_yamllint(self):
        stamp = self.stamp(blog_docs=True, blog_docs_sources=DOCS_SOURCES, blog_sections=support.ALL_SECTIONS)
        assert_passes_yamllint(self, stamp / support.ANSWERS_FILE)


class AnswersFileValuesTest(support.StampTestCase, unittest.TestCase):
    def test_a_line_separator_in_a_docs_source_stays_in_the_answers_file(self):
        # U+2028 breaks a line for Python and for YAML, so an indentation that splits on it changes the answer.
        source = {**DOCS_SOURCES[0], "title": "Tool\u2028of Acme"}
        answers = (self.stamp(blog_docs=True, blog_docs_sources=[source]) / support.ANSWERS_FILE).read_text()
        self.assertIn("Tool\u2028", answers)


class UpdateOfOldAnswersTest(support.StampTestCase, unittest.TestCase):
    """A blog whose answers file has the form of OLD_ANSWERS_TEMPLATE, updated with `copier update`."""

    def setUp(self):
        super().setUp()
        source = self.work / "scaffold"
        support.stage_scaffold(support.ROOT, source)
        answers_template = source / "template" / "{{ _copier_conf.answers_file }}.jinja"
        current = answers_template.read_text()
        answers_template.write_text(OLD_ANSWERS_TEMPLATE)
        support.git(source, "init", "-q")
        self.release(source, "v1")
        self.blog = self.work / "blog"
        # Answers that differ from the defaults, so an update that cannot read them shows.
        data = self.work / "answers.json"
        answers = {**support.REQUIRED, "blog_docs": True, "blog_docs_sources": DOCS_SOURCES, "blog_sections": ["publications"]}
        data.write_text(json.dumps(answers))
        self.run_copier("copy", "--defaults", "--quiet", "--vcs-ref", "v1", "--data-file", str(data), str(source), str(self.blog))
        self.old_answers = (self.blog / support.ANSWERS_FILE).read_text()
        support.git(self.blog, "init", "-q")
        support.git(self.blog, "add", "-A")
        support.git(self.blog, "commit", "-q", "-m", "stamp")
        answers_template.write_text(current)
        self.release(source, "v2")
        self.run_copier("update", "--defaults", "--quiet", "--vcs-ref", "v2", "--answers-file", support.ANSWERS_FILE, cwd=self.blog)

    def release(self, source: Path, tag: str):
        """Commit the files of `source`, changed or not, and tag the commit `tag`."""
        support.git(source, "add", "-A")
        support.git(source, "commit", "-q", "--allow-empty", "-m", tag)
        support.git(source, "tag", tag)

    def run_copier(self, *args, cwd=None):
        result = support.copier_run(*args, cwd=cwd)
        self.assertEqual(result.returncode, 0, f"copier {args} failed:\n{result.stdout}{result.stderr}")

    @unittest.expectedFailure
    def test_the_update_keeps_the_old_answers_and_writes_a_file_that_passes_yamllint(self):
        self.assertIn("blog_docs_sources:\n-   branch: main\n", self.old_answers)
        self.assertIn("blog_sections:\n- publications\n", self.old_answers)
        answers = (self.blog / support.ANSWERS_FILE).read_text()
        self.assertIn("_commit: v2\n", answers)
        self.assertIn(
            "blog_docs_sources:\n"
            "  - branch: main\n"
            "    dir: docs\n"
            "    name: tool\n"
            "    repo_url: https://github.com/acme/tool\n"
            "    title: Tool\n"
            "  - branch: trunk\n"
            "    dir: handbook\n"
            "    name: lib\n"
            "    repo_url: https://github.com/acme/lib\n"
            "    title: Lib\n"
            "    weight: 20\n",
            answers,
        )
        self.assertIn("blog_sections:\n  - publications\n", answers)
        assert_passes_yamllint(self, self.blog / support.ANSWERS_FILE)


if __name__ == "__main__":
    unittest.main()

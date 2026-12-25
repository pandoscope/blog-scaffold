"""The answers file of a stamp passes the yamllint configuration of the agentic template, and Copier reads it back (#34).

Needs Copier, git and yamllint, at the version .pre-commit-config.yaml pins, on PATH.
"""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support
from support import yaml_scalar

# The configuration the agentic template stamps into a repository; this repository's file is such a stamp.
YAMLLINT_CONFIG = support.ROOT / ".yamllint.yaml"
ANSWERS_TEMPLATE = "template/{{ _copier_conf.answers_file }}.jinja"
# The answers template of the releases before #34, which wrote a list at its key's margin with three spaces after its hyphen.
RELEASED_TEMPLATE = "# Changes here will be overwritten by Copier; NEVER EDIT MANUALLY\n{{ _copier_answers|to_nice_yaml -}}\n"
GIT_IDENTITY = ["-c", "user.name=Test", "-c", "user.email=test@example.org"]

# A docs source with what the question's validator lets through: lists and mappings inside it, and a text of two lines.
NESTED = {
    "name": "nested",
    "title": "Nested",
    "repo_url": "https://github.com/acme/nested",
    "branch": "main",
    "dir": "docs",
    "tags": ["a", "b: c"],
    "text": "two\nlines\n",
    "more": {"list": [["x", "y"], {"key": ["z"]}], "empty": [], "none": {}, "On": True, "nothing": None},
}

SOURCES = [
    {"name": "tool", "title": "Tool", "repo_url": "https://github.com/acme/tool", "branch": "main", "dir": "docs", "weight": 10},
    {"name": "wiki", "title": 'Wiki: "notes"' + " and a title that PyYAML folds" * 4, "repo_url": "https://forge.example/acme/wiki", "branch": "trunk", "dir": "."},
    NESTED,
]


def find_yamllint() -> str:
    """Return the yamllint binary on PATH.

    Errors:
        AssertionError naming the install command when PATH has no yamllint.
    """
    found = shutil.which("yamllint")
    if found is None:
        raise AssertionError("yamllint not found on PATH: install the version .pre-commit-config.yaml pins, e.g. pipx install yamllint")
    return found


def lint(answers_file: Path) -> subprocess.CompletedProcess:
    """Run yamllint --strict with the agentic template's configuration on `answers_file`; return the finished process."""
    command = [find_yamllint(), "--strict", "-c", str(YAMLLINT_CONFIG), str(answers_file)]
    return subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL)


class AnswersFileTestCase(support.StampTestCase):
    def assert_lints(self, stamp: Path):
        answers_file = stamp / support.ANSWERS_FILE
        result = lint(answers_file)
        self.assertEqual(result.returncode, 0, f"{result.stdout}{result.stderr}\n{answers_file.read_text()}")


class LintTest(AnswersFileTestCase, unittest.TestCase):
    def test_the_answers_file_of_a_stamp_with_docs_sources_passes_yamllint(self):
        self.assert_lints(self.stamp(blog_docs=True, blog_docs_sources=SOURCES))

    def test_the_answers_file_of_a_stamp_with_the_default_answers_passes_yamllint(self):
        self.assert_lints(self.stamp())

    def test_the_answers_file_of_a_stamp_with_no_section_passes_yamllint(self):
        self.assert_lints(self.stamp(blog_sections=[]))

    def test_the_answers_file_passes_yamllint_with_lists_and_mappings_inside_a_docs_source(self):
        self.assert_lints(self.stamp(blog_docs=True, blog_docs_sources=[NESTED]))

    def test_the_answers_file_writes_a_list_indented_under_its_key_with_one_space_after_the_hyphen(self):
        answers = (self.stamp(blog_docs=True, blog_docs_sources=SOURCES[:1]) / support.ANSWERS_FILE).read_text()
        self.assertIn("blog_docs_sources:\n  - branch: main\n    dir: docs\n    name: tool\n", answers)
        self.assertIn("blog_sections:\n  - posts\n  - series\n  - articles\n", answers)

    def test_the_answers_file_keeps_the_line_of_each_scalar_answer_as_released(self):
        answers = (self.stamp() / support.ANSWERS_FILE).read_text().splitlines()
        self.assertEqual(answers[0], "# Changes here will be overwritten by Copier; NEVER EDIT MANUALLY")
        for line in ("blog_author: Pando", "blog_comments: ''", "blog_docs: false", "blog_theme_color: '#ff8000'"):
            with self.subTest(line=line):
                self.assertIn(line, answers)
        keys = [line.partition(":")[0] for line in answers[1:] if line[:1] not in (" ", "-")]
        self.assertEqual(keys, sorted(keys))


class UpdateTest(AnswersFileTestCase, unittest.TestCase):
    """Updates of a blog between releases of a scaffold repository of the test's own."""

    def setUp(self):
        super().setUp()
        self.repo = self.work / "scaffold"
        support.stage_scaffold(support.ROOT, self.repo)
        self.git(self.repo, "init", "--quiet", "--initial-branch", "main")

    def git(self, cwd: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(cwd), *GIT_IDENTITY, *args], capture_output=True, text=True, check=True)

    def release(self, tag: str, path: str, text: str) -> None:
        """Write `text` to the file `path` of the scaffold, commit it and tag the commit `tag`."""
        (self.repo / path).write_text(text)
        self.git(self.repo, "add", "--all")
        self.git(self.repo, "commit", "--quiet", "--allow-empty", "-m", f"release {tag}")
        self.git(self.repo, "tag", tag)

    def copier(self, *args: str, cwd: Path | None = None) -> None:
        result = support.copier_run(*args, cwd=cwd)
        self.assertEqual(result.returncode, 0, f"copier {args} failed:\n{result.stdout}{result.stderr}")

    def blog(self, tag: str) -> Path:
        """Stamp a blog with docs sources from the release `tag`, and commit it; return the blog."""
        blog = self.work / "blog"
        data_file = self.work / "answers.json"
        data_file.write_text(json.dumps({**support.REQUIRED, "blog_docs": True, "blog_docs_sources": SOURCES}))
        self.copier("copy", "--defaults", "--quiet", "--vcs-ref", tag, "--data-file", str(data_file), str(self.repo), str(blog))
        self.git(blog, "init", "--quiet")
        self.git(blog, "add", "--all")
        self.git(blog, "commit", "--quiet", "-m", f"stamp of {tag}")
        return blog

    def update(self, blog: Path, tag: str) -> None:
        self.copier("update", "--defaults", "--quiet", "--vcs-ref", tag, "--answers-file", support.ANSWERS_FILE, cwd=blog)

    def assert_keeps_the_answers(self, blog: Path, tag: str):
        answers = (blog / support.ANSWERS_FILE).read_text()
        self.assertEqual(yaml_scalar(answers, "_commit"), tag)
        params = (blog / "config" / "_default" / "params.yaml").read_text()
        self.assertEqual(json.loads(yaml_scalar(params, "docs.sources")), SOURCES)
        self.assertEqual(yaml_scalar(answers, "blog_title"), support.REQUIRED["blog_title"])

    def test_an_update_reads_the_answers_file_a_release_before_the_change_wrote(self):
        current = (self.repo / ANSWERS_TEMPLATE).read_text()
        self.release("v1.0.0", ANSWERS_TEMPLATE, RELEASED_TEMPLATE)
        self.release("v1.1.0", ANSWERS_TEMPLATE, current)
        blog = self.blog("v1.0.0")
        self.assertIn("blog_docs_sources:\n-   branch: main\n", (blog / support.ANSWERS_FILE).read_text())
        self.update(blog, "v1.1.0")
        self.assert_keeps_the_answers(blog, "v1.1.0")
        self.assert_lints(blog)

    def test_an_update_reads_the_answers_file_it_wrote_itself(self):
        layout = "template/layouts/single.html"
        self.release("v1.1.0", layout, (self.repo / layout).read_text())
        self.release("v1.2.0", layout, (self.repo / layout).read_text() + "{{/* a change of the next release */}}\n")
        blog = self.blog("v1.1.0")
        self.update(blog, "v1.2.0")
        self.assert_keeps_the_answers(blog, "v1.2.0")
        self.assert_lints(blog)


if __name__ == "__main__":
    unittest.main()

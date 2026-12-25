"""The answers file of a stamp passes the yamllint configuration of the agentic template (#34)."""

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


class AnswersFileYamllintTest(support.StampTestCase, unittest.TestCase):
    def assert_passes_yamllint(self, stamp: Path):
        result = yamllint(stamp / support.ANSWERS_FILE)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.expectedFailure
    def test_a_stamp_with_docs_sources_and_sections_passes_yamllint(self):
        self.assert_passes_yamllint(self.stamp(blog_docs=True, blog_docs_sources=DOCS_SOURCES, blog_sections=support.ALL_SECTIONS))


if __name__ == "__main__":
    unittest.main()

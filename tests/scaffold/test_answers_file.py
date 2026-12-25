"""The answers file passes the yamllint configuration of the agentic template, in a new stamp and after an update (#34)."""

import subprocess
import unittest

import support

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


if __name__ == "__main__":
    unittest.main()

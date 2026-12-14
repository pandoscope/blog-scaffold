"""The repository holds the sources of the recorder, not their compiled files."""

import subprocess
import unittest

import support


def git(*args):
    return subprocess.run(
        ["git", "-C", str(support.ROOT), *args], check=True, capture_output=True, text=True
    ).stdout


class TrackedFilesTest(unittest.TestCase):
    def test_no_compiled_python_file_is_tracked(self):
        tracked = git("ls-files", "--", "scripts/reference").splitlines()
        compiled = [path for path in tracked if "__pycache__/" in path or path.endswith(".pyc")]
        self.assertEqual(compiled, [])

    def test_gitignore_covers_the_compiled_files_of_the_tests(self):
        path = "scripts/reference/tests/__pycache__/test_tracked.cpython-313.pyc"
        ignored = git("check-ignore", "--no-index", "--", path).splitlines()
        self.assertEqual(ignored, [path])


if __name__ == "__main__":
    unittest.main()

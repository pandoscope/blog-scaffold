"""The leak scan fails on an identity string in the scaffold or in a stamp rendered from it (#7).

The strings come from PUSH_BLOCKLIST, a secret of the repository, so no list of them is committed here.
"""

import contextlib
import io
import os
import subprocess
import unittest

import support
from leaks import LeakScanError, main, scan_scaffold
from stamp import find_copier

SECRET = "Quentin Hidden"


class ScanTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.root = self.work / "repo"
        template = self.root / "template"
        template.mkdir(parents=True)
        (self.root / "copier.yml").write_text("_subdirectory: template\n\nblog_owner:\n  type: str\n  default: Example Owner\n")
        (template / "about.md.jinja").write_text("Written by {{ blog_owner }}.\n")
        (template / "static.txt").write_text("Nothing to see.\n")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def scan(self, answers=None, blocklist=f"{SECRET}=pb:person"):
        values = [(blocklist.split("=")[0], blocklist.split("=")[1])]
        return scan_scaffold(self.root, answers or {}, values, find_copier(None))

    def test_a_clean_scaffold_and_stamp_pass(self):
        self.assertEqual(self.scan(), [])

    def test_a_string_in_a_file_of_the_scaffold_fails(self):
        (self.root / "template" / "static.txt").write_text(f"Kind regards, {SECRET}\n")
        problems = self.scan()
        self.assertTrue(any("template/static.txt" in line and "pb:person" in line for line in problems), problems)

    def test_a_string_in_copier_yml_fails(self):
        (self.root / "copier.yml").write_text(f"_subdirectory: template\n# {SECRET}\n")
        self.assertTrue(any("copier.yml" in line for line in self.scan()))

    def test_a_string_that_only_the_stamp_holds_fails(self):
        problems = self.scan(answers={"blog_owner": SECRET})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("stamp: about.md", problems[0])

    def test_matches_regardless_of_case(self):
        (self.root / "template" / "static.txt").write_text(SECRET.upper())
        self.assertNotEqual(self.scan(), [])

    def test_names_the_entry_never_the_string(self):
        (self.root / "template" / "static.txt").write_text(SECRET)
        problems = self.scan()
        self.assertNotEqual(problems, [])
        self.assertEqual([line for line in problems if SECRET.lower() in line.lower()], [])


class MainTest(unittest.TestCase):
    def run_main(self, blocklist):
        saved = os.environ.get("PUSH_BLOCKLIST")
        self.addCleanup(lambda: os.environ.__setitem__("PUSH_BLOCKLIST", saved) if saved is not None else os.environ.pop("PUSH_BLOCKLIST", None))
        if blocklist is None:
            os.environ.pop("PUSH_BLOCKLIST", None)
        else:
            os.environ["PUSH_BLOCKLIST"] = blocklist
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main([])
        return code, out.getvalue()

    def test_fails_without_the_list(self):
        with self.assertRaisesRegex(LeakScanError, "PUSH_BLOCKLIST"):
            self.run_main(None)

    def test_fails_on_an_empty_list(self):
        with self.assertRaisesRegex(LeakScanError, "PUSH_BLOCKLIST"):
            self.run_main(" | ")

    def test_this_scaffold_passes_a_list_it_does_not_hold(self):
        code, out = self.run_main("zz-no-such-identity-zz=pb:none")
        self.assertEqual(code, 0, out)

    def test_this_scaffold_fails_on_a_string_it_holds(self):
        code, out = self.run_main("Jane Example=pb:author")
        self.assertEqual(code, 1)
        self.assertIn("pb:author", out)
        self.assertIn("stamp: ", out)
        self.assertNotIn("Jane Example", out)


if __name__ == "__main__":
    unittest.main()

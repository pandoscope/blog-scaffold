"""The leak scan fails on an identity string in the scaffold or in a stamp rendered from it (#7).

The strings come from two secrets of the repository, PUSH_BLOCKLIST and SCAFFOLD_BLOCKLIST,
so no list of them is committed here; the tests use made-up strings.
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

    def scan(self, answers=None, entries=((SECRET, "pb:person", "PUSH_BLOCKLIST"),)):
        return scan_scaffold(self.root, answers or {}, list(entries), find_copier(None))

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

    def test_a_hit_names_its_file_and_line(self):
        (self.root / "template" / "static.txt").write_text(f"Nothing to see.\nKind regards,\n{SECRET}\n")
        self.assertEqual(
            self.scan(),
            ["template/static.txt:3 carries PUSH_BLOCKLIST pb:person", "stamp: static.txt:3 carries PUSH_BLOCKLIST pb:person"],
        )

    def test_a_hit_names_the_secret_of_its_entry(self):
        (self.root / "template" / "static.txt").write_text("Made by Zelda Unseen.\n")
        entries = [(SECRET, "pb:person", "PUSH_BLOCKLIST"), ("Zelda Unseen", "sb:origin", "SCAFFOLD_BLOCKLIST")]
        self.assertEqual(
            self.scan(entries=entries),
            ["template/static.txt:1 carries SCAFFOLD_BLOCKLIST sb:origin", "stamp: static.txt:1 carries SCAFFOLD_BLOCKLIST sb:origin"],
        )


class MainTest(unittest.TestCase):
    def set_env(self, name, value):
        saved = os.environ.get(name)
        self.addCleanup(lambda: os.environ.__setitem__(name, saved) if saved is not None else os.environ.pop(name, None))
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value

    def run_main(self, blocklist, own=None):
        self.set_env("PUSH_BLOCKLIST", blocklist)
        self.set_env("SCAFFOLD_BLOCKLIST", own)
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
        code, out = self.run_main("zz-no-such-identity-zz=pb:none", own="zz-no-such-origin-zz=sb:none")
        self.assertEqual(code, 0, out)

    def test_this_scaffold_fails_on_a_string_it_holds(self):
        code, out = self.run_main("Pando=pb:author")
        self.assertEqual(code, 1)
        self.assertIn("PUSH_BLOCKLIST pb:author", out)
        self.assertIn("stamp: ", out)
        self.assertNotIn("Pando", out)

    def test_without_its_own_list_says_so_and_passes(self):
        code, out = self.run_main("zz-no-such-identity-zz=pb:none", own=None)
        self.assertEqual(code, 0, out)
        self.assertIn("SCAFFOLD_BLOCKLIST is unset or empty", out)

    def test_an_empty_own_list_says_so_and_passes(self):
        code, out = self.run_main("zz-no-such-identity-zz=pb:none", own=" | ")
        self.assertEqual(code, 0, out)
        self.assertIn("SCAFFOLD_BLOCKLIST is unset or empty", out)

    def test_fails_on_a_string_of_its_own_list_that_the_scaffold_holds(self):
        code, out = self.run_main("zz-no-such-identity-zz=pb:none", own="Pando=sb:mascot")
        self.assertEqual(code, 1, out)
        self.assertIn("SCAFFOLD_BLOCKLIST sb:mascot", out)
        self.assertNotIn("Pando", out)
        self.assertRegex(out, r"(?m)^\S[^\n]*:\d+ carries SCAFFOLD_BLOCKLIST sb:mascot$")

    def test_the_own_list_reads_the_format_of_push_blocklist(self):
        code, out = self.run_main("zz-no-such-identity-zz=pb:none", own="zz-none-zz | Pando")
        self.assertEqual(code, 1, out)
        self.assertIn("SCAFFOLD_BLOCKLIST entry 2", out)
        self.assertNotIn("entry 1", out)


class WorkflowTest(unittest.TestCase):
    def test_the_ci_job_hands_the_scan_both_secrets(self):
        workflow = (support.ROOT / ".github" / "workflows" / "scaffold.yml").read_text()
        job = workflow[workflow.index("\n  leaks:\n") :]
        self.assertIn("PUSH_BLOCKLIST: ${{ secrets.PUSH_BLOCKLIST }}", job)
        self.assertIn("SCAFFOLD_BLOCKLIST: ${{ secrets.SCAFFOLD_BLOCKLIST }}", job)


if __name__ == "__main__":
    unittest.main()

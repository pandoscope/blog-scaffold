"""Read, write and compare the recorded reference."""

import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401 (puts the recorder on sys.path)
from compare import check_defects, diff_records, read_reference, write_reference

DEFECT = {
    "ticket": "pandoscope/blog-scaffold#1",
    "defect": "A date renders broken.",
    "evidence": [
        {"file": "citations.html", "contains": "%!d(float64=02)"},
        {"file": "purls.json", "lacks": "72fx4cdww"},
    ],
}


class WriteReadTest(unittest.TestCase):
    def setUp(self):
        self.ref = Path(tempfile.mkdtemp())

    def test_round_trip_keeps_defects_and_readme(self):
        (self.ref / "defects.json").write_text("[]\n")
        (self.ref / "README.md").write_text("# Reference\n")
        write_reference(self.ref, {"urls.txt": "/\n"})
        self.assertEqual(read_reference(self.ref), {"urls.txt": "/\n"})
        self.assertEqual((self.ref / "defects.json").read_text(), "[]\n")
        self.assertEqual((self.ref / "README.md").read_text(), "# Reference\n")

    def test_round_trip_keeps_files_in_subdirectories(self):
        write_reference(self.ref, {"urls.txt": "/\n", "jsonld/posts/a/index.json": "[]\n"})
        self.assertEqual(read_reference(self.ref), {"jsonld/posts/a/index.json": "[]\n", "urls.txt": "/\n"})

    def test_write_removes_files_and_directories_no_longer_recorded(self):
        write_reference(self.ref, {"jsonld/index.json": "[]\n", "jsonld/posts/a/index.json": "[]\n"})
        write_reference(self.ref, {"jsonld/index.json": "[]\n"})
        self.assertFalse((self.ref / "jsonld" / "posts").exists())
        self.assertTrue((self.ref / "jsonld" / "index.json").is_file())

    def test_write_removes_files_no_longer_recorded(self):
        write_reference(self.ref, {"urls.txt": "/\n", "old.json": "{}\n"})
        write_reference(self.ref, {"urls.txt": "/\n"})
        self.assertFalse((self.ref / "old.json").exists())


class DiffTest(unittest.TestCase):
    def test_equal_records_have_no_diff(self):
        self.assertEqual(diff_records({"a": "1\n"}, {"a": "1\n"}), [])

    def test_changed_file_shows_in_diff(self):
        diff = "".join(diff_records({"urls.txt": "/\n/a/\n"}, {"urls.txt": "/\n/b/\n"}))
        self.assertIn("--- reference/urls.txt", diff)
        self.assertIn("+++ build/urls.txt", diff)
        self.assertIn("-/a/", diff)
        self.assertIn("+/b/", diff)

    def test_missing_and_extra_files_show_in_diff(self):
        diff = "".join(diff_records({"a": "1\n"}, {"b": "2\n"}))
        self.assertIn("-1", diff)
        self.assertIn("+2", diff)


class DefectsTest(unittest.TestCase):
    def test_defect_that_shows_has_no_problem(self):
        record = {"citations.html": 'datetime="2014-%!d(float64=02)"', "purls.json": "[]"}
        self.assertEqual(check_defects([DEFECT], record), [])

    def test_missing_contains_is_a_problem(self):
        record = {"citations.html": 'datetime="2014-02"', "purls.json": "[]"}
        problems = check_defects([DEFECT], record)
        self.assertEqual(len(problems), 1)
        self.assertIn("A date renders broken.", problems[0])
        self.assertIn("citations.html", problems[0])

    def test_present_lacks_is_a_problem(self):
        record = {"citations.html": "%!d(float64=02)", "purls.json": '["72fx4cdww"]'}
        problems = check_defects([DEFECT], record)
        self.assertEqual(len(problems), 1)
        self.assertIn("72fx4cdww", problems[0])

    def test_evidence_in_unrecorded_file_is_a_problem(self):
        problems = check_defects([DEFECT], {"purls.json": "[]"})
        self.assertEqual(len(problems), 1)
        self.assertIn("citations.html", problems[0])


if __name__ == "__main__":
    unittest.main()

"""The command line: record the reference, or check a build against it."""

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import support
from build import HugoError
from record import ANSWERS, main
from stamp import StampError

DEFECTS = [
    {
        "ticket": "pandoscope/blog-scaffold#1",
        "defect": "package.json names a test file that does not exist.",
        "evidence": [{"file": "npm-scripts.json", "contains": '"scripts/missing.test.ts": false'}],
    }
]


class RecordCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.template = self.tmp / "template"
        support.write_template(self.template)
        subprocess.run(["git", "init", "-q", str(self.template)], check=True)
        self.site = self.tmp / "site"
        support.write_site(self.site)
        self.hugo = support.fake_hugo(self.tmp, self.site)
        self.npm = support.fake_npm(self.tmp)
        self.ref = self.tmp / "reference"
        self.ref.mkdir()
        (self.ref / "defects.json").write_text(json.dumps(DEFECTS))

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = main([*args, "--hugo", self.hugo, "--npm", self.npm], self.template, self.ref)
        return code, out.getvalue()

    def test_record_writes_each_part(self):
        code, _ = self.run_main()
        self.assertEqual(code, 0)
        names = sorted(path.relative_to(self.ref).as_posix() for path in self.ref.rglob("*") if path.is_file())
        self.assertEqual(
            names,
            [
                "aliases.json",
                "citations.html",
                "defects.json",
                "docs-on/aliases.json",
                "docs-on/citations.html",
                "docs-on/jsonld/index.json",
                "docs-on/jsonld/posts/two--id/index.json",
                "docs-on/jsonld/tags/index.json",
                "docs-on/purls.json",
                "docs-on/redirects.txt",
                "docs-on/urls.txt",
                "jsonld/index.json",
                "jsonld/posts/two--id/index.json",
                "jsonld/tags/index.json",
                "npm-scripts.json",
                "purls.json",
                "redirects.txt",
                "urls.txt",
            ],
        )

    def test_records_a_second_build_with_the_docs_switch_on(self):
        docs_site = self.tmp / "docs-site"
        support.write_docs_site(docs_site)
        os.environ["FAKE_HUGO_DOCS_SITE"] = str(docs_site)
        code, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("/docs/install/\n", (self.ref / "docs-on" / "urls.txt").read_text())
        self.assertIn("/docs/install/", json.loads((self.ref / "docs-on" / "docs.json").read_text()))
        self.assertEqual((self.ref / "docs-on" / "llms.txt").read_text(), support.LLMS)

    def test_records_the_first_build_with_the_docs_switch_as_the_site_sets_it(self):
        docs_site = self.tmp / "docs-site"
        support.write_docs_site(docs_site)
        os.environ["FAKE_HUGO_DOCS_SITE"] = str(docs_site)
        self.run_main()
        self.assertNotIn("/docs/", (self.ref / "urls.txt").read_text())
        self.assertFalse((self.ref / "docs.json").exists())
        self.assertFalse((self.ref / "llms.txt").exists())

    def test_records_the_npm_scripts_once(self):
        self.run_main()
        self.assertTrue((self.ref / "npm-scripts.json").is_file())
        self.assertFalse((self.ref / "docs-on" / "npm-scripts.json").exists())

    def test_check_fails_when_the_build_with_docs_differs(self):
        docs_site = self.tmp / "docs-site"
        support.write_docs_site(docs_site)
        os.environ["FAKE_HUGO_DOCS_SITE"] = str(docs_site)
        self.run_main()
        (docs_site / "docs" / "new").mkdir()
        (docs_site / "docs" / "new" / "index.html").write_text("<html></html>")
        code, out = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("+++ build/docs-on/urls.txt", out)
        self.assertIn("+/docs/new/", out)

    def test_check_passes_when_build_matches(self):
        self.run_main()
        code, _ = self.run_main("--check")
        self.assertEqual(code, 0)

    def test_check_fails_when_build_differs(self):
        self.run_main()
        (self.site / "posts" / "new").mkdir()
        (self.site / "posts" / "new" / "index.html").write_text("<html></html>")
        code, out = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("+/posts/new/", out)
        self.assertIn("record.py", out)

    def test_check_fails_without_a_recorded_reference(self):
        code, out = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("+++ build/urls.txt", out)

    def test_record_fails_when_a_defect_no_longer_shows(self):
        (self.template / "scripts" / "missing.test.ts").write_text("export {};\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("package.json names a test file", out)
        self.assertIn("defects.json", out)

    def test_check_fails_when_a_defect_no_longer_shows(self):
        self.run_main()
        (self.ref / "defects.json").write_text(json.dumps([{**DEFECTS[0], "evidence": [{"file": "urls.txt", "contains": "/gone/"}]}]))
        code, out = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("/gone/", out)

    def test_installs_the_packages_with_the_given_npm(self):
        self.run_main()
        npm_log = json.loads((self.tmp / "npm-log.json").read_text())
        self.assertEqual(npm_log["args"], ["ci", "--no-audit", "--no-fund"])

    def test_wrong_hugo_version_fails(self):
        os.environ["FAKE_HUGO_VERSION"] = support.PINNED.replace("0.136.5", "0.150.0")
        with self.assertRaisesRegex(HugoError, "0.150.0"):
            self.run_main("--check")

    def test_prints_pinned_hugo_version(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--pinned-hugo-version"], self.template, self.ref)
        self.assertEqual((code, out.getvalue()), (0, "0.136.5\n"))


class StampedRecordTest(unittest.TestCase):
    """Given no site, the recorder builds a stamp of the scaffold, rendered with the reference answers (#7)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "repo"
        (self.root / "template").mkdir(parents=True)
        (self.root / "copier.yml").write_text("_subdirectory: template\n")
        (self.root / "template" / "hugo.yaml.jinja").write_text("title: {{ blog_title }}\n")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.site = self.tmp / "site"
        support.write_site(self.site)
        self.hugo = support.fake_hugo(self.tmp, self.site)
        self.npm = support.fake_npm(self.tmp)
        self.copier = support.fake_copier(self.tmp)
        self.ref = self.tmp / "reference"
        self.ref.mkdir()
        (self.ref / "defects.json").write_text(json.dumps(DEFECTS))

    def run_main(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = main(["--hugo", self.hugo, "--npm", self.npm, "--copier", self.copier], ref_dir=self.ref, root=self.root)
        return code, out.getvalue()

    def test_renders_the_scaffold_with_the_reference_answers(self):
        code, _ = self.run_main()
        self.assertEqual(code, 0)
        log = json.loads((self.tmp / "copier-log.json").read_text())
        self.assertEqual(log["answers"], json.loads(ANSWERS.read_text()))
        self.assertEqual(log["staged"], ["copier.yml", "template/hugo.yaml.jinja"])

    def test_builds_the_stamp(self):
        self.run_main()
        self.assertIn("/posts/two--id/\n", (self.ref / "urls.txt").read_text())

    def test_a_failed_stamp_stops_the_recorder(self):
        os.environ["FAKE_COPIER_FAIL"] = "1"
        self.addCleanup(os.environ.pop, "FAKE_COPIER_FAIL", None)
        with self.assertRaisesRegex(StampError, "copier says no"):
            self.run_main()


class ReferenceAnswersTest(unittest.TestCase):
    def setUp(self):
        self.answers = json.loads(ANSWERS.read_text())

    def test_turn_on_every_optional_section(self):
        self.assertEqual(self.answers["blog_sections"], ["posts", "series", "articles", "projects", "publications"])

    def test_deploy_to_netlify(self):
        self.assertEqual(self.answers["blog_hosting"], "netlify")


if __name__ == "__main__":
    unittest.main()

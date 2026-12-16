"""The example content is seeded once, the legal pages are empty placeholders, and no font file ships (#7)."""

import json
import os
import shutil
import subprocess
import unittest

import support

FONT_SUFFIXES = {".woff", ".woff2", ".ttf", ".otf", ".eot"}
LEGAL_PAGES = ["content/privacy.md", "content/imprint.md"]
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Scaffold Test",
    "GIT_AUTHOR_EMAIL": "scaffold-test@example.org",
    "GIT_COMMITTER_NAME": "Scaffold Test",
    "GIT_COMMITTER_EMAIL": "scaffold-test@example.org",
}


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env={**os.environ, **GIT_ENV})


class FontTest(unittest.TestCase):
    def test_the_scaffold_ships_no_font_file(self):
        fonts = [path.relative_to(support.ROOT).as_posix() for path in support.TEMPLATE.rglob("*") if path.suffix.lower() in FONT_SUFFIXES]
        self.assertEqual(fonts, [])


class LegalPagesTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.site = self.stamp()

    def test_each_legal_page_has_a_title_and_no_text(self):
        for page in LEGAL_PAGES:
            front, body = support.front_matter((self.site / page).read_text())
            self.assertRegex(front, r"(?m)^title: \S", page)
            self.assertEqual(body.strip(), "", page)

    def test_a_legal_page_stays_unpublished_until_it_has_text(self):
        for page in LEGAL_PAGES:
            front, _ = support.front_matter((self.site / page).read_text())
            self.assertRegex(front, r"(?m)^draft: true$", page)


class SeededOnceTest(support.StampTestCase, unittest.TestCase):
    """A blog stamped from v1 and updated to v2 keeps its own example content and gets the rest of v2."""

    EDITED = "content/posts/example-post-part-one/index.md"
    UNTOUCHED = "content/posts/example-post-part-two/index.md"
    EDITED_DOCS = "content/docs/getting-started.md"
    DELETED_DOCS = "content/docs/writing/links.md"

    def setUp(self):
        super().setUp()
        self.source = self.work / "scaffold"
        support.stage_scaffold(support.ROOT, self.source)
        git(self.source, "init", "-q")
        git(self.source, "add", "-A")
        git(self.source, "commit", "-q", "-m", "v1")
        git(self.source, "tag", "v1")
        self.blog = self.work / "blog"
        data = self.work / "answers.json"
        data.write_text(json.dumps(support.REQUIRED))
        self.run_copier("copy", "--defaults", "--quiet", "--vcs-ref", "v1", "--data-file", str(data), str(self.source), str(self.blog))
        git(self.blog, "init", "-q")
        git(self.blog, "add", "-A")
        git(self.blog, "commit", "-q", "-m", "stamp")
        self.untouched = (self.blog / self.UNTOUCHED).read_text()
        (self.blog / self.EDITED).write_text("---\ntitle: My own post\n---\n\nMine.\n")
        (self.blog / self.EDITED_DOCS).write_text("---\ntitle: My own docs\n---\n\nMine.\n")
        (self.blog / self.DELETED_DOCS).unlink()
        shutil.rmtree(self.blog / "content" / "series")
        (self.blog / "content" / "privacy.md").unlink()
        git(self.blog, "add", "-A")
        git(self.blog, "commit", "-q", "-m", "make the blog mine")
        self.release_v2()
        self.run_copier("update", "--defaults", "--quiet", "--vcs-ref", "v2", "--answers-file", support.ANSWERS_FILE, cwd=self.blog)

    def run_copier(self, *args, cwd=None):
        result = support.copier_run(*args, cwd=cwd)
        self.assertEqual(result.returncode, 0, f"copier {args} failed:\n{result.stdout}{result.stderr}")

    def release_v2(self):
        """Change example content, two docs pages and a file of the scaffold in the source, and tag v2."""
        template = self.source / "template"
        for name in [self.EDITED, self.UNTOUCHED]:
            source = template / f"{name}.jinja"
            source.write_text(source.read_text() + "\nA line of v2.\n")
        (template / "content" / "posts" / "new-example").mkdir()
        (template / "content" / "posts" / "new-example" / "index.md").write_text("---\ntitle: New in v2\n---\n")
        (template / "content" / "series" / "_index.md").write_text("---\ntitle: Series of v2\n---\n")
        for name in [self.EDITED_DOCS, self.DELETED_DOCS]:
            (template / name).write_text("---\ntitle: Docs of v2\n---\n")
        (template / "README-citations.md").write_text((template / "README-citations.md").read_text() + "\nA line of v2.\n")
        git(self.source, "add", "-A")
        git(self.source, "commit", "-q", "-m", "v2")
        git(self.source, "tag", "v2")

    def test_an_edited_example_page_stays_as_the_blog_has_it(self):
        self.assertEqual((self.blog / self.EDITED).read_text(), "---\ntitle: My own post\n---\n\nMine.\n")

    def test_an_untouched_example_page_stays_as_it_was_seeded(self):
        self.assertEqual((self.blog / self.UNTOUCHED).read_text(), self.untouched)

    def test_a_deleted_example_section_stays_deleted(self):
        self.assertFalse((self.blog / "content" / "series").exists())

    def test_a_deleted_legal_page_stays_deleted(self):
        self.assertFalse((self.blog / "content" / "privacy.md").exists())

    def test_new_example_content_is_not_added(self):
        self.assertFalse((self.blog / "content" / "posts" / "new-example").exists())

    def test_an_edited_docs_page_stays_as_the_blog_has_it(self):
        self.assertEqual((self.blog / self.EDITED_DOCS).read_text(), "---\ntitle: My own docs\n---\n\nMine.\n")

    def test_a_deleted_docs_page_stays_deleted(self):
        self.assertFalse((self.blog / self.DELETED_DOCS).exists())

    def test_the_rest_of_the_scaffold_follows_it(self):
        self.assertTrue((self.blog / "README-citations.md").read_text().endswith("\nA line of v2.\n"))
        self.assertIn("_commit: v2", (self.blog / support.ANSWERS_FILE).read_text())


if __name__ == "__main__":
    unittest.main()

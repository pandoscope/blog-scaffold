"""Extract the docs section and llms.txt of a built site (#8)."""

import json
import tempfile
import unittest
from pathlib import Path

import support
from extract import record
from extract_docs import docs_pages, llms_text


class DocsPagesTest(unittest.TestCase):
    def setUp(self):
        self.site = Path(tempfile.mkdtemp()) / "site"
        support.write_docs_site(self.site)

    def test_records_title_menu_sidebar_and_links_of_each_docs_page(self):
        self.assertEqual(
            json.loads(docs_pages(self.site)),
            {
                "/docs/install/": {
                    "title": "Install | Example",
                    "menu": ["/posts/", "/docs/"],
                    "sidebar": ["/docs/", "/docs/install/"],
                    "links": ["/docs/", "/docs/install/#run-it"],
                }
            },
        )

    def test_skips_alias_pages(self):
        self.assertNotIn("/docs/setup/", json.loads(docs_pages(self.site)))

    def test_skips_pages_outside_the_docs_section(self):
        self.assertEqual(list(json.loads(docs_pages(self.site))), ["/docs/install/"])

    def test_records_empty_lists_for_a_docs_page_without_menu_sidebar_or_main(self):
        (self.site / "docs" / "bare").mkdir()
        (self.site / "docs" / "bare" / "index.html").write_text("<html><body>bare</body></html>")
        self.assertEqual(
            json.loads(docs_pages(self.site))["/docs/bare/"],
            {"title": "", "menu": [], "sidebar": [], "links": []},
        )

    def test_returns_none_for_a_site_without_docs_pages(self):
        site = Path(tempfile.mkdtemp()) / "site"
        support.write_site(site)
        self.assertIsNone(docs_pages(site))


class LlmsTextTest(unittest.TestCase):
    def test_returns_the_site_llms_txt(self):
        site = Path(tempfile.mkdtemp()) / "site"
        support.write_docs_site(site)
        self.assertEqual(llms_text(site), support.LLMS)

    def test_returns_none_for_a_site_without_llms_txt(self):
        site = Path(tempfile.mkdtemp()) / "site"
        support.write_site(site)
        self.assertIsNone(llms_text(site))


class RecordTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.template = self.tmp / "template"
        support.write_template(self.template)

    def test_record_holds_docs_json_and_llms_txt_of_a_site_with_docs(self):
        site = self.tmp / "site"
        support.write_docs_site(site)
        built = record(site, self.template)
        self.assertEqual(built["llms.txt"], support.LLMS)
        self.assertIn("/docs/install/", json.loads(built["docs.json"]))

    def test_record_holds_neither_for_a_site_without_docs(self):
        site = self.tmp / "site"
        support.write_site(site)
        built = record(site, self.template)
        self.assertNotIn("llms.txt", built)
        self.assertNotIn("docs.json", built)


if __name__ == "__main__":
    unittest.main()

"""Extract the recorded parts of a built site."""

import json
import tempfile
import unittest
from pathlib import Path

import support
from extract import (
    ExtractError,
    alias_pages,
    citation_markup,
    jsonld,
    npm_script_files,
    purls,
    record,
    redirects,
    url_list,
)


class ExtractTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.site = self.tmp / "site"
        support.write_site(self.site)
        self.template = self.tmp / "template"
        support.write_template(self.template)

    def test_url_list_names_every_file_and_directory_pages(self):
        self.assertEqual(
            url_list(self.site),
            "/\n/_redirects\n/css/site.css\n/posts/two--id/\n/posts/two/\n/purls.json\n/tags/\n",
        )

    def test_purls_is_indented(self):
        self.assertEqual(json.loads(purls(self.site)), json.loads(support.PURLS))
        self.assertIn('\n  {\n    "id": "id"', purls(self.site))

    def test_missing_purls_fails(self):
        (self.site / "purls.json").unlink()
        with self.assertRaisesRegex(ExtractError, "purls.json"):
            purls(self.site)

    def test_redirects_is_the_netlify_rules_as_built(self):
        self.assertEqual(redirects(self.site), support.REDIRECTS)

    def test_missing_redirects_fails(self):
        (self.site / "_redirects").unlink()
        with self.assertRaisesRegex(ExtractError, "_redirects"):
            redirects(self.site)

    def test_alias_pages_map_alias_to_target(self):
        self.assertEqual(
            json.loads(alias_pages(self.site)),
            {"/posts/two/": "https://example.org/posts/two--id/"},
        )

    def test_citation_markup_records_inline_citations_and_bibliography(self):
        markup = citation_markup(self.site)
        lines = markup.split("\n<cite")
        self.assertTrue(markup.startswith("<!-- /posts/two--id/ -->\n<cite class=inline-citation itemscope>"))
        self.assertEqual(len(lines), 3)
        self.assertIn("<cite class=inline-citation-number itemscope>", markup)
        self.assertIn("\n<section class=bibliography itemscope><h2>References</h2>", markup)

    def test_citation_markup_records_the_style_blocks_of_the_shortcodes(self):
        markup = citation_markup(self.site)
        self.assertEqual(markup.count("<style>.inline-citation{font-style:normal}</style>"), 2)
        self.assertEqual(markup.count("<style>.bibliography{margin-top:2rem}</style>"), 1)
        self.assertTrue(markup.endswith("</ol></section>\n<style>.bibliography{margin-top:2rem}</style>\n"))

    def test_citation_markup_skips_other_style_blocks(self):
        self.assertNotIn(".x{}", citation_markup(self.site))

    def test_citation_markup_keeps_the_order_of_the_page(self):
        markup = citation_markup(self.site)
        order = [
            "\n<cite class=inline-citation ",
            "\n<style>.inline-citation",
            "\n<cite class=inline-citation-number ",
            "\n<section class=bibliography ",
            "\n<style>.bibliography",
        ]
        positions = [markup.index(marker) for marker in order]
        self.assertEqual(positions, sorted(positions))
        between = markup[positions[2] : positions[3]]
        self.assertIn("\n<style>.inline-citation", between)

    def test_citation_markup_skips_pages_without_citations(self):
        self.assertNotIn("/tags/", citation_markup(self.site))
        self.assertNotIn("<!-- / -->", citation_markup(self.site))

    def test_jsonld_records_one_file_per_page(self):
        self.assertEqual(
            {name: json.loads(content) for name, content in jsonld(self.site).items()},
            {
                "jsonld/index.json": [{"@type": "WebSite"}, [{"@type": "Person"}]],
                "jsonld/posts/two--id/index.json": [{"@type": "BlogPosting", "name": "Two"}],
                "jsonld/tags/index.json": [],
            },
        )

    def test_jsonld_names_the_file_of_a_page_that_is_a_file(self):
        (self.site / "404.html").write_text('<script type=application/ld+json>{"@type":"WebPage"}</script>')
        self.assertEqual(json.loads(jsonld(self.site)["jsonld/404.html.json"]), [{"@type": "WebPage"}])

    def test_jsonld_skips_alias_pages(self):
        self.assertNotIn("jsonld/posts/two/index.json", jsonld(self.site))

    def test_jsonld_fails_on_invalid_block_naming_the_url(self):
        (self.site / "tags" / "index.html").write_text("<script type=application/ld+json>{oops</script>")
        with self.assertRaisesRegex(ExtractError, "/tags/"):
            jsonld(self.site)

    def test_npm_script_files_flags_missing_files(self):
        self.assertEqual(
            json.loads(npm_script_files(self.template)),
            {
                "build": {},
                "ids": {"scripts/ids.ts": True},
                "test": {"scripts/missing.test.ts": False},
            },
        )

    def test_missing_package_json_fails(self):
        (self.template / "package.json").unlink()
        with self.assertRaisesRegex(ExtractError, "package.json"):
            npm_script_files(self.template)

    def test_record_holds_each_part(self):
        self.assertEqual(
            sorted(record(self.site, self.template)),
            [
                "aliases.json",
                "citations.html",
                "jsonld/index.json",
                "jsonld/posts/two--id/index.json",
                "jsonld/tags/index.json",
                "npm-scripts.json",
                "purls.json",
                "redirects.txt",
                "urls.txt",
            ],
        )


if __name__ == "__main__":
    unittest.main()

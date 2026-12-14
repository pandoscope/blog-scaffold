"""The committed reference of template/ and the CI job that guards it."""

import json
import re
import unittest

import support
from compare import check_defects, read_reference

REFERENCE = support.ROOT / "reference"
WORKFLOW = support.ROOT / ".github" / "workflows" / "reference.yml"


def defects():
    return json.loads((REFERENCE / "defects.json").read_text())


def defect_about(text):
    matches = [entry for entry in defects() if text in entry["defect"]]
    if len(matches) != 1:
        raise AssertionError(f"expected one defect about {text!r} in defects.json, found {len(matches)}")
    return matches[0]


class CommittedReferenceTest(unittest.TestCase):
    def test_records_urls(self):
        urls = read_reference(REFERENCE)["urls.txt"].splitlines()
        self.assertIn("/", urls)
        self.assertIn("/posts/example-post-part-two--72icepdm5/", urls)
        self.assertIn("/purls.json", urls)

    def test_records_purls(self):
        ids = [entry["id"] for entry in json.loads(read_reference(REFERENCE)["purls.json"])]
        self.assertIn("72icepdm5", ids)

    def test_records_alias_pages(self):
        aliases = json.loads(read_reference(REFERENCE)["aliases.json"])
        self.assertEqual(
            aliases["/posts/example-post-part-two/"],
            "https://example.org/posts/example-post-part-two--72icepdm5/",
        )

    def test_records_citation_and_bibliography_markup(self):
        markup = read_reference(REFERENCE)["citations.html"]
        self.assertIn("<!-- /posts/example-post-part-two--72icepdm5/ -->", markup)
        self.assertIn("<cite class=inline-citation ", markup)
        self.assertIn("<cite class=inline-citation-number ", markup)
        self.assertIn("<section class=bibliography ", markup)

    def test_records_the_dates_of_a_webpage(self):
        # The month and day of a CSL date are floats once unmarshalled (#4).
        markup = read_reference(REFERENCE)["citations.html"]
        self.assertIn("datetime=2014-02-25>(2014, February 25).", markup)
        self.assertIn("datetime=2025-01-06>\nRetrieved January 6, 2025, from", markup)
        self.assertNotIn("%!d(", markup)

    def test_records_the_style_blocks_of_the_citation_shortcodes(self):
        markup = read_reference(REFERENCE)["citations.html"]
        self.assertIn("\n<style>.inline-citation{", markup)
        self.assertIn("\n<style>.bibliography{", markup)

    def test_records_jsonld_of_each_page_kind(self):
        recorded = read_reference(REFERENCE)
        kinds = {
            "jsonld/index.json": "WebSite",
            "jsonld/posts/example-post-part-two--72icepdm5/index.json": "BlogPosting",
            "jsonld/articles/claude-shannon/index.json": "Article",
            "jsonld/projects/example-project--72fx4cdww/index.json": "SoftwareApplication",
        }
        for name, kind in kinds.items():
            types = [block.get("@type") for block in json.loads(recorded[name]) if isinstance(block, dict)]
            self.assertIn(kind, types, name)
        self.assertIn("jsonld/publications/example-thesis-2013--10.5555-example.12345678/index.json", recorded)
        self.assertIn("jsonld/tags/index.json", recorded)

    def test_records_the_title_of_a_tag_spelled_two_ways(self):
        # "information theory" and "information-theory" are one term; without a term page,
        # Hugo titles it after whichever page it reads first, and the build differs between runs.
        blocks = json.loads(read_reference(REFERENCE)["jsonld/tags/information-theory/index.json"])
        self.assertEqual(blocks[0]["name"], "Information Theory")

    def test_every_recorded_file_stays_under_the_token_cap(self):
        # The cap of the file-length hook: about bytes / 4 tokens, at most 10000.
        over = {
            path.relative_to(REFERENCE).as_posix(): len(path.read_bytes()) // 4
            for path in REFERENCE.rglob("*")
            if path.is_file() and len(path.read_bytes()) // 4 > 10000
        }
        self.assertEqual(over, {})


class FontsTest(unittest.TestCase):
    def test_serves_the_bundled_fonts_of_the_default_pack(self):
        urls = read_reference(REFERENCE)["urls.txt"].splitlines()
        self.assertIn("/dist/font/Inter.var.woff2", urls)
        self.assertIn("/dist/font/JetBrainsMono.var.ttf", urls)

    def test_ships_no_font_files_of_its_own(self):
        urls = read_reference(REFERENCE)["urls.txt"].splitlines()
        self.assertEqual([url for url in urls if url.startswith("/fonts/")], [])


class KnownDefectsTest(unittest.TestCase):
    def test_every_defect_shows_in_the_reference(self):
        self.assertEqual(check_defects(defects(), read_reference(REFERENCE)), [])

    def test_every_defect_names_its_ticket(self):
        for entry in defects():
            self.assertEqual(entry["ticket"], "pandoscope/blog-scaffold#1", entry["defect"])

    def test_marks_the_project_missing_from_purls(self):
        evidence = defect_about("missing from purls.json")["evidence"]
        self.assertIn({"file": "urls.txt", "contains": "/projects/example-project--72fx4cdww/"}, evidence)
        self.assertIn({"file": "purls.json", "lacks": "72fx4cdww"}, evidence)

    def test_marks_the_missing_test_file(self):
        evidence = defect_about("test file that does not exist")["evidence"]
        self.assertIn({"file": "npm-scripts.json", "contains": '"scripts/generate-ids.test.ts": false'}, evidence)


class ContinuousIntegrationTest(unittest.TestCase):
    def test_pull_requests_run_the_check(self):
        workflow = WORKFLOW.read_text()
        self.assertRegex(workflow, re.compile(r"^on:\n(  .*\n)*  pull_request:", re.M))
        self.assertIn("python3 scripts/reference/record.py --check", workflow)

    def test_ci_runs_these_tests(self):
        self.assertIn("python3 -m unittest discover -s scripts/reference/tests", WORKFLOW.read_text())

    def test_ci_installs_the_pinned_hugo(self):
        self.assertIn("scripts/reference/install-hugo.sh", WORKFLOW.read_text())

    def test_ci_installs_the_pinned_node(self):
        workflow = WORKFLOW.read_text()
        self.assertIn('["build"]["environment"]["NODE_VERSION"]', workflow)
        self.assertRegex(workflow, r"uses: actions/setup-node@[0-9a-f]{40} # v\d+")
        self.assertIn("node-version: ${{ steps.pins.outputs.node }}", workflow)


if __name__ == "__main__":
    unittest.main()

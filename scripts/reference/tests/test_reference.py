"""The committed reference of template/ and the CI job that guards it."""

import json
import os
import re
import unittest
from urllib.parse import urlsplit

import support
from compare import check_defects, read_reference
from stamp import built_stamp_under_test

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
        self.assertIn("/blog/example-post-part-two--72icepdm5/", urls)
        self.assertIn("/purls.json", urls)

    def test_records_purls(self):
        ids = [entry["id"] for entry in json.loads(read_reference(REFERENCE)["purls.json"])["entries"]]
        self.assertIn("72icepdm5", ids)

    def test_records_alias_pages(self):
        aliases = json.loads(read_reference(REFERENCE)["aliases.json"])
        self.assertEqual(
            aliases["/blog/72icepdm5/"],
            "https://example.org/blog/example-post-part-two--72icepdm5/",
        )

    def test_records_citation_and_bibliography_markup(self):
        markup = read_reference(REFERENCE)["citations.html"]
        self.assertIn("<!-- /blog/example-post-part-two--72icepdm5/ -->", markup)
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
            "jsonld/blog/example-post-part-two--72icepdm5/index.json": "WebPage",
            "jsonld/kb/articles/claude-shannon/index.json": "CollectionPage",
            "jsonld/projects/example-project--72fx4cdww/index.json": "CollectionPage",
            "jsonld/publications/example-thesis-2013--10.5555-example.12345678/index.json": "Article",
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


SITE = "https://example.org"


def jsonld_blocks(name):
    """Return the JSON-LD blocks recorded for one page, a block holding a list read as its items."""
    blocks = []
    for block in json.loads(read_reference(REFERENCE)[name]):
        blocks.extend(block if isinstance(block, list) else [block])
    return blocks


def block_with_id(name, node_id):
    matches = [block for block in jsonld_blocks(name) if block.get("@id") == node_id]
    if len(matches) != 1:
        raise AssertionError(f"expected one block with @id {node_id!r} in {name}, found {len(matches)}")
    return matches[0]


class StructuredDataTest(unittest.TestCase):
    """modules/blox gives each page its JSON-LD; seo.html adds only what it lacks (#6)."""

    def test_no_page_has_two_blocks_of_one_type(self):
        doubled = {}
        for name in read_reference(REFERENCE):
            if not name.startswith("jsonld/"):
                continue
            types = [block.get("@type") for block in jsonld_blocks(name) if "@type" in block]
            repeated = sorted({kind for kind in types if types.count(kind) > 1})
            if repeated:
                doubled[name] = repeated
        self.assertEqual(doubled, {})

    def test_a_persistent_id_names_the_content_of_its_page(self):
        pages = {
            "blog/example-post-part-two--72icepdm5/": "72icepdm5",
            "projects/example-project--72fx4cdww/": "72fx4cdww",
            "publications/example-thesis-2013--10.5555-example.12345678/": "10.5555-example.12345678",
        }
        for path, purl in pages.items():
            page = f"{SITE}/{path}"
            block = block_with_id(f"jsonld/{path}index.json", f"{page}#{purl}")
            self.assertEqual(block["mainEntityOfPage"], {"@id": page}, path)

    def test_entities_become_mentions(self):
        page = f"{SITE}/blog/example-post-part-one--72fzmb82r/"
        block = block_with_id("jsonld/blog/example-post-part-one--72fzmb82r/index.json", f"{page}#72fzmb82r")
        self.assertEqual(
            block["mentions"],
            [
                {"@type": "Thing", "name": "Claude Shannon", "sameAs": "https://en.wikipedia.org/wiki/Claude_Shannon"},
                {
                    "@type": "Thing",
                    "name": "Information theory",
                    "sameAs": "https://en.wikipedia.org/wiki/Information_theory",
                },
            ],
        )

    def test_the_added_block_carries_only_the_id_and_the_mentions(self):
        page = f"{SITE}/blog/example-post-part-one--72fzmb82r/"
        block = block_with_id("jsonld/blog/example-post-part-one--72fzmb82r/index.json", f"{page}#72fzmb82r")
        self.assertEqual(sorted(block), ["@context", "@id", "mainEntityOfPage", "mentions"])

    def test_every_post_page_holds_one_blog_posting(self):
        # modules/blox types a page BlogPosting only when the page is of type blog.
        posts = sorted(path.parent.name for path in (support.reference_stamp() / "content" / "posts").glob("*/index.md"))
        recorded = sorted(
            name.split("/")[2]
            for name in read_reference(REFERENCE)
            # The posts at /blog/<slug>/ (#33), beside the series list at /blog/series/.
            if re.fullmatch(r"jsonld/blog/(?!series/)[^/]+/index\.json", name)
        )
        self.assertEqual([name.rsplit("--", 1)[0] for name in recorded], posts)
        counts = {
            name: [block.get("@type") for block in jsonld_blocks(f"jsonld/blog/{name}/index.json")].count("BlogPosting")
            for name in recorded
        }
        self.assertEqual(counts, {name: 1 for name in recorded})

    def test_a_page_without_a_persistent_id_or_entities_gets_no_added_block(self):
        for name in ("jsonld/index.json", "jsonld/blog/index.json", "jsonld/kb/articles/claude-shannon/index.json"):
            added = [block for block in jsonld_blocks(name) if "mainEntityOfPage" in block and "@type" not in block]
            self.assertEqual(added, [], name)


class DocsSwitchOffTest(unittest.TestCase):
    """The build as the site sets the switch, off: as before the docs section existed (#8)."""

    def setUp(self):
        self.recorded = read_reference(REFERENCE)

    def test_serves_no_docs_page(self):
        urls = self.recorded["urls.txt"].splitlines()
        self.assertEqual([url for url in urls if url.startswith("/docs/")], [])

    def test_serves_no_llms_txt(self):
        self.assertNotIn("/llms.txt", self.recorded["urls.txt"].splitlines())
        self.assertNotIn("llms.txt", self.recorded)
        self.assertNotIn("docs.json", self.recorded)


def docs_on_record() -> dict[str, str]:
    """Return the record of the build with the docs switch on, under docs-on/.

    Under $STAMP, the record of the build of a stamp with the docs section on (#10); else reference/ as committed.
    """
    stamp = built_stamp_under_test()
    if stamp is None:
        return read_reference(REFERENCE)
    return {f"docs-on/{name}": content for name, content in support.stamp_docs_record(stamp).items()}


def docs_on_origin() -> str:
    """Return the scheme and host of the build with the docs switch on: the stamp's under $STAMP, else the reference's."""
    stamp = built_stamp_under_test()
    if stamp is None:
        return "https://example.org"
    parts = urlsplit(support.base_url(stamp))
    return f"{parts.scheme}://{parts.netloc}"


def docs_on_has_posts() -> bool:
    """Return whether the build with the docs switch on has a posts section: the stamp's content under $STAMP; the reference has one."""
    stamp = built_stamp_under_test()
    if stamp is None:
        return True
    return (stamp / "content" / "posts").is_dir()


class DocsSwitchOnTest(unittest.TestCase):
    """The build with the docs switch on, recorded in reference/docs-on/ (#8), or the build of the stamp that $STAMP names (#10)."""

    def setUp(self):
        self.recorded = docs_on_record()
        self.docs = json.loads(self.recorded["docs-on/docs.json"])
        self.urls = self.recorded["docs-on/urls.txt"].splitlines()

    def posts(self):
        """Return the URL and title of each post, from the JSON-LD of the build."""
        found = {}
        for name, content in self.recorded.items():
            match = re.fullmatch(r"docs-on/jsonld(/blog/(?!series/)[^/]+/)index.json", name)
            for block in json.loads(content) if match else []:
                if isinstance(block, dict) and block.get("@type") == "BlogPosting":
                    found[match.group(1)] = block["headline"]
        return found

    @unittest.skipIf(os.environ.get("STAMP"), "a stamp has one build, with the docs section on; the reference records two")
    def test_records_both_builds(self):
        self.assertIn("urls.txt", self.recorded)
        self.assertIn("docs-on/urls.txt", self.recorded)

    def test_serves_the_example_docs(self):
        self.assertIn("/docs/", self.docs)
        nested = [url for url in self.docs if url.count("/") == 5]
        self.assertNotEqual(nested, [], "no page two levels below /docs/")

    def test_every_docs_page_has_the_sidebar_with_every_docs_page(self):
        for url, page in self.docs.items():
            self.assertEqual([docs for docs in self.docs if docs not in page["sidebar"]], [], url)

    def test_the_main_menu_has_a_docs_entry(self):
        for url, page in self.docs.items():
            self.assertIn("/docs/", page["menu"], url)

    def test_the_links_between_docs_pages_point_to_rendered_pages(self):
        links = [link for page in self.docs.values() for link in page["links"]]
        self.assertEqual([link for link in links if ".md" in link], [])
        targets = {link.split("#")[0] for link in links if link.startswith("/docs/")}
        self.assertEqual(targets - set(self.docs), set())
        self.assertTrue(any("#" in link for link in links if link.startswith("/docs/")))

    def test_llms_txt_lists_every_docs_page_and_every_post_with_title_and_url(self):
        llms = self.recorded["docs-on/llms.txt"]
        titles = {url: page["title"].split(" | ")[0] for url, page in self.docs.items()}
        listed = {**titles, **self.posts()}
        self.assertEqual(len(self.posts()) > 0, docs_on_has_posts())
        for url, title in listed.items():
            self.assertIn(f"[{title}]({docs_on_origin()}{url})", llms)

    def test_llms_txt_starts_with_the_theme_policy_lines(self):
        self.assertTrue(self.recorded["docs-on/llms.txt"].startswith("# llms.txt generated by Hugo Blox\nallow: /\n"))

    def test_the_home_serves_no_feed_that_could_hold_a_docs_page(self):
        # outputs.home of template/config/_default/hugo.yaml has no RSS: the home has no feed.
        self.assertNotIn("/index.xml", self.urls)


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


class ContinuousIntegrationTest(unittest.TestCase):
    def test_pull_requests_run_the_check(self):
        workflow = WORKFLOW.read_text()
        self.assertRegex(workflow, re.compile(r"^on:\n(  .*\n)*  pull_request:", re.M))
        self.assertIn("python3 scripts/reference/record.py --check", workflow)

    def test_ci_runs_these_tests(self):
        self.assertIn("python3 -m unittest discover -s scripts/reference/tests", WORKFLOW.read_text())

    def test_ci_runs_these_tests_with_the_pinned_hugo(self):
        # The tests of the link hook build a fixture site with the pinned Hugo (#8).
        workflow = WORKFLOW.read_text()
        install = workflow.index("scripts/reference/install-hugo.sh")
        tests = workflow.index("python3 -m unittest discover -s scripts/reference/tests")
        self.assertLess(install, tests)
        step = workflow[workflow.rindex("- name:", 0, tests) : tests]
        self.assertIn("HUGO: ${{ runner.temp }}/hugo/hugo", step)

    def test_ci_installs_the_pinned_hugo(self):
        self.assertIn("scripts/reference/install-hugo.sh", WORKFLOW.read_text())

    def test_ci_installs_the_pinned_node(self):
        workflow = WORKFLOW.read_text()
        self.assertIn('["build"]["environment"]["NODE_VERSION"]', workflow)
        self.assertRegex(workflow, r"uses: actions/setup-node@[0-9a-f]{40} # v\d+")
        self.assertIn("node-version: ${{ steps.pins.outputs.node }}", workflow)


if __name__ == "__main__":
    unittest.main()

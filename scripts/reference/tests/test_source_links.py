"""The link render hook resolves the relative links of a docs source's pages (#9)."""

import unittest

import support
from hugo_fixture import build_sources_fixture, docs_page
from test_docs_sources import DEMO, TREE

LINKS = """\
# Links

- [readme](../README.md)
- [decision](../decisions/0001-use-hugo.md)
- [slash](../decisions/)
- [noslash](../decisions)
- [heading](front.md#other-heading)
- [title](../decisions/0001-use-hugo.md#1-use-hugo)
- [plot](img/plot.png)
- [banner](img/banner.avif)
- [query](front.md?tab=a#other-heading)
- [code](../../src/main.go)
- [repo readme](../../README.md#install)
- [external](https://example.com/x)
- [own](#links)
- [section](./)
- [conf](../conf.py)
"""


def build_with_links(body: str):
    """Build the demo source with docs/guide/links.md holding `body`; return Hugo's completed process."""
    result, _ = build_sources_fixture([DEMO], {**TREE, "demo/docs/guide/links.md": f"# Links\n\n{body}\n"})
    return result


class SourceLinksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result, out = build_sources_fixture([DEMO], {**TREE, "demo/docs/guide/links.md": LINKS})
        if result.returncode != 0:
            raise AssertionError(f"The fixture failed to build:\n{result.stdout}{result.stderr}")
        cls.content = docs_page(out, "/docs/demo/guide/links/")["content"]

    def assert_link(self, href, text):
        self.assertIn(f'<a href="{href}">{text}</a>', self.content)

    def test_resolves_a_link_to_a_readme_as_its_folder(self):
        self.assert_link("/docs/demo/", "readme")

    def test_resolves_a_link_to_a_file(self):
        self.assert_link("/docs/demo/decisions/0001-use-hugo/", "decision")

    def test_resolves_a_link_to_a_folder_with_a_slash(self):
        self.assert_link("/docs/demo/decisions/", "slash")

    def test_resolves_a_link_to_a_folder_without_a_slash(self):
        self.assert_link("/docs/demo/decisions/", "noslash")

    def test_resolves_a_link_to_a_heading_in_a_file(self):
        self.assert_link("/docs/demo/guide/front/#other-heading", "heading")

    def test_resolves_a_link_to_the_heading_that_became_the_title_to_the_page(self):
        self.assert_link("/docs/demo/decisions/0001-use-hugo/", "title")

    def test_resolves_a_link_to_a_file_of_the_folder(self):
        self.assert_link("/docs/demo/guide/img/plot.png", "plot")

    def test_resolves_a_link_to_an_image_of_any_published_type_to_the_file(self):
        self.assert_link("/docs/demo/guide/img/banner.avif", "banner")

    def test_keeps_the_query(self):
        self.assert_link("/docs/demo/guide/front/?tab=a#other-heading", "query")

    def test_points_a_link_that_leaves_the_docs_folder_to_the_file_on_the_forge(self):
        self.assertIn(
            '<a href="https://forge.example/acme/demo/blob/main/src/main.go" target="_blank" rel="noopener">code</a>',
            self.content,
        )

    def test_keeps_the_fragment_of_a_link_that_leaves_the_docs_folder(self):
        self.assertIn(
            '<a href="https://forge.example/acme/demo/blob/main/README.md#install" target="_blank" rel="noopener">repo readme</a>',
            self.content,
        )

    def test_points_a_link_to_a_file_the_site_does_not_publish_to_the_forge(self):
        self.assertIn(
            '<a href="https://forge.example/acme/demo/blob/main/docs/conf.py" target="_blank" rel="noopener">conf</a>',
            self.content,
        )

    def test_renders_an_external_link_as_the_theme_does(self):
        self.assertIn('<a href="https://example.com/x" target="_blank" rel="noopener">external</a>', self.content)

    def test_keeps_a_link_to_the_heading_that_became_the_title_of_the_page_itself(self):
        self.assert_link("#links", "own")

    def test_resolves_a_link_to_its_own_folder(self):
        self.assert_link("/docs/demo/guide/", "section")


class BrokenSourceLinksTest(unittest.TestCase):
    def assert_fails_naming(self, body, *names):
        result = build_with_links(body)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        for name in names:
            self.assertIn(name, output)

    def test_a_link_to_a_missing_file_fails_the_build(self):
        self.assert_fails_naming("[x](missing.md)", "docs/guide/links.md", '"missing.md"')

    def test_a_link_to_a_missing_folder_fails_the_build(self):
        self.assert_fails_naming("[x](nowhere/)", "docs/guide/links.md", '"nowhere/"')

    def test_a_link_to_a_missing_heading_fails_the_build(self):
        self.assert_fails_naming("[x](front.md#nope)", "docs/guide/links.md", '"front.md#nope"', "docs/guide/front.md")

    def test_a_link_to_a_missing_heading_of_the_page_itself_fails_the_build(self):
        self.assert_fails_naming("[x](#nope)", "docs/guide/links.md", '"#nope"')

    def test_a_link_to_a_missing_file_that_is_no_markdown_fails_the_build(self):
        self.assert_fails_naming("[x](img/missing.png)", "docs/guide/links.md", '"img/missing.png"')

    def test_a_link_that_leaves_the_repository_fails_the_build(self):
        self.assert_fails_naming("[x](../../../elsewhere.md)", "docs/guide/links.md", '"../../../elsewhere.md"')


class RealDocsFolderTest(unittest.TestCase):
    """This repository's docs/ folder, with its glossary, as a docs source."""

    @classmethod
    def setUpClass(cls):
        trees = {}
        docs = support.ROOT / "docs"
        for path in docs.rglob("*"):
            if path.is_file():
                trees[f"blog-scaffold/docs/{path.relative_to(docs)}"] = path.read_text()
        source = {
            "name": "blog-scaffold",
            "title": "blog-scaffold",
            "repo_url": "https://github.com/pandoscope/blog-scaffold",
            "branch": "main",
            "dir": "docs",
        }
        result, out = build_sources_fixture([source], trees)
        cls.result = result
        cls.out = out

    def test_builds_without_a_broken_link(self):
        self.assertEqual(self.result.returncode, 0, self.result.stdout + self.result.stderr)

    def test_a_glossary_entry_takes_its_heading_as_title(self):
        page = docs_page(self.out, "/docs/blog-scaffold/glossary/principal/")
        self.assertEqual(page["title"], "Principal")

    def test_a_glossary_entry_links_another_entry(self):
        page = docs_page(self.out, "/docs/blog-scaffold/glossary/principal/")
        self.assertIn('<a href="/docs/blog-scaffold/glossary/org/">org</a>', page["content"])


if __name__ == "__main__":
    unittest.main()

"""The link render hook of template/ resolves relative Markdown links (#8)."""

import unittest

from hugo_fixture import build_fixture, page

START = page(
    "Start",
    """\
## Overview

- [file](guide/install.md)
- [heading](guide/install.md#run-it)
- [index](guide/_index.md)
- [readme](guide/README.md)
- [slash](guide/)
- [noslash](guide)
- [query](guide/install.md?tab=a#run-it)
- [titled](guide/install.md "Install it")
- [external](https://example.com/x)
- [feed](index.xml)
- [notes](guide/notes.txt)
- [license](../posts/a/LICENSE)
- [same](#overview)
- [mail](mailto:someone@example.org)
- [rooted](/docs/)
""",
)

GUIDE = page("Guide", "[up](../start.md#overview) and [own](./)")

INSTALL = page("Install", "## Run it\n\n[back](../start.md) and [self](install.md#run-it)")

CONTENT = {
    "docs/start.md": START,
    "docs/guide/_index.md": GUIDE,
    "docs/guide/install.md": INSTALL,
    "docs/guide/README.md": page("Guide readme", "readme"),
    "docs/guide/notes.txt": "notes",
    "posts/a/index.md": page(
        "A",
        "[bundle](../b/index.md), [folder](../b/), [diagram](diagram.svg), [plot](../b/img/plot.png)"
        " and [license](LICENSE)",
    ),
    "posts/a/diagram.svg": "<svg/>",
    "posts/a/LICENSE": "license",
    "posts/b/index.md": page("B", "b"),
    "posts/b/img/plot.png": "png",
}


def build_with_start(body: str):
    """Build CONTENT with docs/start.md replaced by `body`; return Hugo's completed process."""
    result, _ = build_fixture({**CONTENT, "docs/start.md": page("Start", f"## Overview\n\n{body}")})
    return result


class ResolvedLinksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result, out = build_fixture(CONTENT)
        if result.returncode != 0:
            raise AssertionError(f"The fixture failed to build:\n{result.stdout}{result.stderr}")
        cls.out = out

    def html(self, url):
        return (self.out / url.strip("/") / "index.html").read_text()

    def test_resolves_a_link_to_a_file(self):
        self.assertIn('<a href="/docs/guide/install/">file</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_a_heading_in_a_file(self):
        self.assertIn('<a href="/docs/guide/install/#run-it">heading</a>', self.html("/docs/start/"))
        self.assertIn('<a href="/docs/start/#overview">up</a>', self.html("/docs/guide/"))

    def test_resolves_a_link_to_a_heading_in_its_own_file(self):
        self.assertIn('<a href="/docs/guide/install/#run-it">self</a>', self.html("/docs/guide/install/"))

    def test_resolves_a_link_to_a_folder_index(self):
        self.assertIn('<a href="/docs/guide/">index</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_a_readme_as_its_folder(self):
        self.assertIn('<a href="/docs/guide/">readme</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_a_folder_with_a_slash(self):
        self.assertIn('<a href="/docs/guide/">slash</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_a_folder_without_a_slash(self):
        self.assertIn('<a href="/docs/guide/">noslash</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_the_own_folder(self):
        self.assertIn('<a href="/docs/guide/">own</a>', self.html("/docs/guide/"))

    def test_resolves_a_link_from_the_folder_index_upwards(self):
        self.assertIn('<a href="/docs/start/">back</a>', self.html("/docs/guide/install/"))

    def test_resolves_a_link_to_a_page_bundle(self):
        html = self.html("/posts/a/")
        self.assertIn('<a href="/posts/b/">bundle</a>', html)
        self.assertIn('<a href="/posts/b/">folder</a>', html)

    def test_keeps_the_query(self):
        self.assertIn('<a href="/docs/guide/install/?tab=a#run-it">query</a>', self.html("/docs/start/"))

    def test_keeps_the_title(self):
        self.assertIn('<a href="/docs/guide/install/" title="Install it">titled</a>', self.html("/docs/start/"))

    def test_renders_an_external_link_as_the_theme_does(self):
        # modules/blox v0.12.0, layouts/_markup/render-link.html: a link starting with "http" opens in a new tab.
        self.assertIn('<a href="https://example.com/x" target="_blank" rel="noopener">external</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_a_resource_of_its_own_bundle(self):
        self.assertIn('<a href="/posts/a/diagram.svg">diagram</a>', self.html("/posts/a/"))

    def test_resolves_a_link_to_a_resource_of_another_bundle(self):
        self.assertIn('<a href="/posts/b/img/plot.png">plot</a>', self.html("/posts/a/"))

    def test_resolves_a_link_to_a_resource_of_a_section(self):
        self.assertIn('<a href="/docs/guide/notes.txt">notes</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_a_file_without_an_extension(self):
        self.assertIn('<a href="/posts/a/LICENSE">license</a>', self.html("/posts/a/"))
        self.assertIn('<a href="/posts/a/LICENSE">license</a>', self.html("/docs/start/"))

    def test_resolves_a_link_to_an_output_of_a_page(self):
        # The feed of the section docs/, as the series pages of template/ link theirs.
        self.assertIn('<a href="/docs/index.xml">feed</a>', self.html("/docs/start/"))

    def test_keeps_a_link_to_a_heading_of_the_same_page(self):
        self.assertIn('<a href="#overview">same</a>', self.html("/docs/start/"))

    def test_keeps_a_link_with_a_scheme(self):
        self.assertIn('<a href="mailto:someone@example.org">mail</a>', self.html("/docs/start/"))

    def test_keeps_a_link_from_the_site_root(self):
        self.assertIn('<a href="/docs/">rooted</a>', self.html("/docs/start/"))


class BrokenLinksTest(unittest.TestCase):
    def assert_fails_naming(self, body, *names):
        result = build_with_start(body)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        for name in names:
            self.assertIn(name, output)

    def test_a_link_to_a_missing_file_fails_the_build(self):
        self.assert_fails_naming("[x](guide/missing.md)", "content/docs/start.md", '"guide/missing.md"')

    def test_a_link_to_a_missing_folder_fails_the_build(self):
        self.assert_fails_naming("[x](nowhere/)", "content/docs/start.md", '"nowhere/"')

    def test_a_link_to_a_missing_readme_fails_the_build(self):
        self.assert_fails_naming("[x](../posts/b/README.md)", "content/docs/start.md", '"../posts/b/README.md"')

    def test_a_link_to_a_missing_folder_index_fails_the_build(self):
        self.assert_fails_naming("[x](../posts/b/_index.md)", "content/docs/start.md", '"../posts/b/_index.md"')

    def test_a_link_to_a_missing_bundle_index_fails_the_build(self):
        self.assert_fails_naming("[x](guide/index.md)", "content/docs/start.md", '"guide/index.md"')

    def test_a_link_to_a_missing_file_named_as_a_folder_fails_the_build(self):
        self.assert_fails_naming("[x](guide.md)", "content/docs/start.md", '"guide.md"')

    def test_a_link_to_a_missing_file_that_is_no_markdown_fails_the_build(self):
        self.assert_fails_naming("[x](guide/missing.png)", "content/docs/start.md", '"guide/missing.png"')

    def test_a_link_to_a_missing_folder_without_a_slash_fails_the_build(self):
        self.assert_fails_naming("[x](nowhere)", "content/docs/start.md", '"nowhere"')

    def test_a_link_to_a_file_with_a_slash_fails_the_build(self):
        self.assert_fails_naming("[x](../posts/a/LICENSE/)", "content/docs/start.md", '"../posts/a/LICENSE/"')

    def test_a_link_to_a_missing_heading_fails_the_build(self):
        self.assert_fails_naming(
            "[x](guide/install.md#nope)", "content/docs/start.md", '"guide/install.md#nope"', "docs/guide/install.md"
        )

    def test_a_link_to_a_missing_heading_of_its_own_file_fails_the_build(self):
        self.assert_fails_naming("[x](start.md#nope)", "content/docs/start.md", '"start.md#nope"')

    def test_a_link_to_a_missing_heading_of_the_same_page_fails_the_build(self):
        self.assert_fails_naming("[x](#nope)", "content/docs/start.md", '"#nope"')

    def test_a_link_that_leaves_the_content_tree_fails_the_build(self):
        self.assert_fails_naming(
            "[x](../../outside.md)", "content/docs/start.md", '"../../outside.md"', "leaves the content tree"
        )


if __name__ == "__main__":
    unittest.main()

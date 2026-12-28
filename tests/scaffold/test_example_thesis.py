"""The example thesis of a stamp: its front matter keys and the links to it and from it (#50).

Needs Copier, the pinned Hugo ($HUGO), npm and Go, as test_builds.py does.
"""

import re
import unittest

from test_builds import BuildTestCase

# The thesis's page: params.purl.slug, then the ID, which is the normalized DOI.
THESIS_PAGE = "publications/example-thesis-2013--10.5555-example.12345678/"


class ExampleThesisBuildTest(BuildTestCase, unittest.TestCase):
    def build_thesis(self):
        """Build a stamp of the publications section; return its publish root and the build's output."""
        site, result = self.run_build(None, "stamp", None, blog_sections=["publications"])
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        return site / "public", output

    @unittest.expectedFailure
    def test_the_build_warns_of_no_deprecated_key(self):
        _, output = self.build_thesis()
        self.assertNotIn("`external_link` is deprecated", output)
        self.assertNotIn("Top-level `doi` is deprecated", output)

    @unittest.expectedFailure
    def test_the_card_of_the_thesis_on_publications_links_to_its_page(self):
        public, _ = self.build_thesis()
        listing = (public / "publications" / "index.html").read_text()
        card = re.search(r'<h3 id="?card-title-[^>]*><a href="?([^" >]+)', listing)
        self.assertIsNotNone(card, listing)
        self.assertEqual(card.group(1), f"/{THESIS_PAGE}")

    def test_the_page_of_the_thesis_links_to_its_doi(self):
        public, _ = self.build_thesis()
        page = (public / THESIS_PAGE / "index.html").read_text()
        # The build is minified: an attribute value without spaces carries no quotes. A DOI ignores case.
        self.assertRegex(page, re.compile(r'href="?https://doi\.org/10\.5555/example\.12345678[" >]', re.I))


if __name__ == "__main__":
    unittest.main()

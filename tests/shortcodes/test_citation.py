"""The citation shortcode on the built example site (#4)."""

import unittest

import support

CITATIONS = "/posts/citations/"


class CitationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = support.build().page(CITATIONS)

    def cites(self):
        return [cite for cite in self.page.find_all("cite") if "ref-content" not in cite.classes()]

    def test_numbers_citations_in_order_of_first_use(self):
        numbers = [cite.find("sup", "cite-num").text() for cite in self.cites()]
        self.assertEqual(numbers, ["1", "2", "3", "4", "1"])

    def test_number_links_to_the_entry_in_the_bibliography(self):
        link = self.cites()[3].find("sup", "cite-num").find("a")
        self.assertEqual(link.attrs["href"], "#ref-book")

    def test_text_links_to_the_url_of_the_entry(self):
        link = self.cites()[0].find("a")
        self.assertEqual(link.text(), "the RDF concepts")
        self.assertEqual(link.attrs["href"], "https://www.w3.org/TR/rdf11-concepts/")

    def test_text_of_an_entry_with_only_a_doi_links_to_the_doi(self):
        link = self.cites()[1].find("a")
        self.assertEqual(link.text(), "a paper on communication")
        self.assertEqual(link.attrs["href"], "https://doi.org/10.1002/j.1538-7305.1948.tb01338.x")

    def test_text_of_an_entry_without_url_or_doi_is_no_link(self):
        cite = self.cites()[2]
        self.assertIn("an internal report", cite.text())
        links = [link.attrs.get("href") for link in cite.find_all("a")]
        self.assertEqual(links, ["#ref-report"])

    def test_no_link_has_an_empty_href(self):
        empty = [link for link in self.page.find_all("a") if "href" in link.attrs and not link.attrs["href"]]
        self.assertEqual(empty, [])

    def test_page_holds_one_style_block_of_the_citations(self):
        blocks = [style for style in self.page.find_all("style") if ".inline-citation" in style.text()]
        self.assertEqual(len(blocks), 1)


class UnknownKeyTest(unittest.TestCase):
    def test_unknown_key_fails_the_build_naming_the_key(self):
        page = "---\ntitle: Unknown\n---\n\n{{< citation key=\"nowhere\" >}}\n"
        bibliography = '[{"id": "somewhere", "type": "book", "title": "Somewhere"}]'
        output = support.failed_build(
            files={"content/posts/unknown/index.md": page, "content/posts/unknown/bibliography.json": bibliography}
        )
        self.assertIn("nowhere", output)


if __name__ == "__main__":
    unittest.main()

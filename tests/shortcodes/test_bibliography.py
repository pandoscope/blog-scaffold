"""The bibliography shortcode on the built example site (#4)."""

import unittest

import support

CITATIONS = "/posts/citations/"


class BibliographyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = support.build().page(CITATIONS)
        cls.section = cls.page.find("section", "bibliography")

    def entry(self, key):
        return self.section.find("li", id=f"ref-{key}")

    def test_lists_the_cited_entries_in_citation_order(self):
        ids = [item.attrs["id"] for item in self.section.find_all("li", "reference")]
        self.assertEqual(ids, ["ref-web", "ref-journal", "ref-report", "ref-book"])

    def test_numbers_each_entry(self):
        numbers = [item.find("span", "ref-number").text() for item in self.section.find_all("li", "reference")]
        self.assertEqual(numbers, ["1.", "2.", "3.", "4."])

    def test_names_the_authors_in_apa_style(self):
        self.assertEqual(self.entry("web").find("span", "authors").text(), "Cyganiak, R. & Wood, D.")
        self.assertEqual(self.entry("journal").find("span", "authors").text(), "Shannon, C. E.")
        self.assertEqual(self.entry("report").find("span", "authors").text(), "Example Group")

    def test_shows_volume_issue_and_pages(self):
        self.assertEqual(self.entry("journal").find("span", "publication-info").text(), "27 (3), 379-423")

    def test_shows_the_publisher_and_its_place(self):
        self.assertEqual(self.entry("book").find("span", "publisher").text(), "Example Press, Cambridge, MA")

    def test_links_the_doi(self):
        link = self.entry("journal").find("span", "DOI").find("a")
        self.assertEqual(link.attrs["href"], "https://doi.org/10.1002/j.1538-7305.1948.tb01338.x")

    def test_links_the_isbn_to_the_url(self):
        link = self.entry("book").find("span", "ISBN").find("a")
        self.assertEqual(link.text(), "978-0-00-000000-2")
        self.assertEqual(link.attrs["href"], "https://example.org/an-example-book")

    def test_shows_the_access_date_of_a_webpage(self):
        self.assertTrue(self.entry("web").find_all("time", "accessed"))

    def test_page_holds_one_style_block_of_the_bibliography(self):
        blocks = [style for style in self.page.find_all("style") if ".bibliography" in style.text()]
        self.assertEqual(len(blocks), 1)


if __name__ == "__main__":
    unittest.main()

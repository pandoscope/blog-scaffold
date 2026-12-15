"""The show and link switches of the bibliography, under params.bibliography, turned off (#4)."""

import unittest

import support

CITATIONS = "/posts/citations/"


class SwitchOffTest(unittest.TestCase):
    """Each switch turned off on its own, the others left at their default."""

    def entry(self, switch, key):
        page = support.build(params={"bibliography": {switch: False}}).page(CITATIONS)
        return page.find("section", "bibliography").find("li", id=f"ref-{key}")

    def test_show_access_date_off_hides_the_access_date(self):
        web = self.entry("showAccessDate", "web")
        self.assertEqual(web.find_all("time", "accessed"), [])
        self.assertEqual(web.find("span", "web-citation").find("a").attrs["href"], "https://www.w3.org/TR/rdf11-concepts/")

    def test_link_doi_off_shows_the_doi_unlinked(self):
        doi = self.entry("linkDOI", "journal").find("span", "DOI")
        self.assertIn("https://doi.org/10.1002/j.1538-7305.1948.tb01338.x", doi.text())
        self.assertEqual(doi.find_all("a"), [])

    def test_link_isbn_off_shows_the_isbn_unlinked(self):
        isbn = self.entry("linkISBN", "book").find("span", "ISBN")
        self.assertIn("978-0-00-000000-2", isbn.text())
        self.assertEqual(isbn.find_all("a"), [])

    def test_show_publisher_off_hides_the_publisher(self):
        self.assertEqual(self.entry("showPublisher", "book").find_all("span", "publisher"), [])

    def test_show_pages_off_hides_the_pages(self):
        info = self.entry("showPages", "journal").find("span", "publication-info")
        self.assertEqual(info.text(), "27 (3)")

    def test_show_volume_off_hides_volume_and_issue(self):
        info = self.entry("showVolume", "journal").find("span", "publication-info")
        self.assertEqual(info.text(), "379-423")


class SwitchValueTest(unittest.TestCase):
    def test_a_switch_that_is_not_a_boolean_fails_the_build_naming_it(self):
        output = support.failed_build(params={"bibliography": {"linkDOI": "no"}})
        self.assertIn("linkDOI", output)


if __name__ == "__main__":
    unittest.main()

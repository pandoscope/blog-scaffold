"""The citation shortcodes emit valid HTML and schema.org microdata (#4)."""

import unittest

import support
from html_tree import item_value

CITATIONS = "/posts/citations/"
SCHEMA = "https://schema.org/"
# The schema.org types the shortcodes use; each is a type schema.org defines.
SCHEMA_TYPES = {"CreativeWork", "Periodical", "PropertyValue"}


class MarkupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = support.build().page(CITATIONS).find("main")
        cls.items = [element for element in cls.main.descendants() if "itemscope" in element.attrs]

    def test_every_item_has_a_schema_org_type(self):
        types = sorted({item.attrs.get("itemtype", "") for item in self.items})
        unknown = [name for name in types if name.removeprefix(SCHEMA) not in SCHEMA_TYPES]
        self.assertEqual(unknown, [])

    def test_every_type_belongs_to_an_item(self):
        orphans = [element for element in self.main.descendants() if "itemtype" in element.attrs and "itemscope" not in element.attrs]
        self.assertEqual(orphans, [])

    def test_the_bibliography_is_a_typed_item(self):
        section = self.main.find("section", "bibliography")
        self.assertIn("itemscope", section.attrs)
        self.assertEqual(section.attrs.get("itemtype"), f"{SCHEMA}CreativeWork")

    def test_each_reference_is_a_citation_of_the_bibliography(self):
        for item in self.main.find("section", "bibliography").find_all("li", "reference"):
            self.assertEqual(item.attrs.get("itemprop"), "citation", item)
            self.assertEqual(item.attrs.get("itemtype"), f"{SCHEMA}CreativeWork", item)

    def test_every_link_property_has_a_url(self):
        empty = [link for link in self.main.find_all("a") if "itemprop" in link.attrs and not link.attrs.get("href")]
        self.assertEqual(empty, [])

    def test_every_time_element_has_a_datetime(self):
        missing = [time for time in self.main.find_all("time") if not time.attrs.get("datetime")]
        self.assertEqual(missing, [])

    def test_every_identifier_has_its_type_and_value(self):
        for identifier in self.main.find_all(itemtype=f"{SCHEMA}PropertyValue"):
            self.assertTrue(identifier.find_all(itemprop="propertyID"), identifier)
            self.assertTrue(identifier.find_all(itemprop="value"), identifier)

    def test_the_value_of_an_isbn_is_the_isbn(self):
        isbn = self.main.find("span", "ISBN")
        self.assertEqual(item_value(isbn.find(itemprop="value")), "978-0-00-000000-2")

    def test_the_value_of_a_doi_is_the_doi(self):
        doi = self.main.find("span", "DOI")
        self.assertEqual(item_value(doi.find(itemprop="value")), "10.1002/j.1538-7305.1948.tb01338.x")


class UnlinkedIdentifierTest(unittest.TestCase):
    def test_an_unlinked_identifier_keeps_its_value(self):
        params = {"bibliography": {"linkDOI": False, "linkISBN": False}}
        main = support.build(params=params).page(CITATIONS).find("main")
        self.assertEqual(item_value(main.find("span", "ISBN").find(itemprop="value")), "978-0-00-000000-2")
        self.assertEqual(item_value(main.find("span", "DOI").find(itemprop="value")), "10.1002/j.1538-7305.1948.tb01338.x")


if __name__ == "__main__":
    unittest.main()

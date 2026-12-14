"""The wiki and article shortcodes on the built example site (#4)."""

import unittest
from urllib.parse import unquote

import support

WIKIPEDIA = "https://en.wikipedia.org/wiki/"


class WikiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        main = support.build().page("/posts/links/").find("main")
        cls.links = {link.text(): link for link in main.find_all("a")}

    def target(self, text):
        return unquote(self.links[text].attrs["href"])

    def test_short_form_keeps_the_case_of_the_text(self):
        self.assertEqual(self.target("Turing test"), f"{WIKIPEDIA}Turing_test")

    def test_short_form_keeps_non_ascii_letters_and_apostrophes(self):
        self.assertEqual(
            self.target("Gödel's incompleteness theorems"), f"{WIKIPEDIA}Gödel's_incompleteness_theorems"
        )

    def test_short_form_keeps_parentheses(self):
        self.assertEqual(self.target("Mercury (planet)"), f"{WIKIPEDIA}Mercury_(planet)")

    def test_full_form_takes_the_slug_as_given(self):
        self.assertEqual(self.target("RDF"), f"{WIKIPEDIA}Resource_Description_Framework")

    def test_article_links_to_the_article_under_the_base_url(self):
        self.assertEqual(self.links["Claude Shannon"].attrs["href"], "/blog/articles/claude-shannon/")


if __name__ == "__main__":
    unittest.main()

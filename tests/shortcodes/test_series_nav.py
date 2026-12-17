"""The series-nav shortcode on an example site whose base URL has a path (#4)."""

import unittest

import support


class SeriesNavTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = support.build()

    def links(self, url):
        return [link.attrs["href"] for link in self.site.page(url).find("main").find_all("a")]

    def test_links_to_the_series_under_the_base_url(self):
        self.assertEqual(self.links("/posts/series-one/"), ["/blog/series/example-series/"] * 2)

    def test_the_linked_series_page_exists(self):
        self.assertTrue((self.site.public / "series" / "example-series" / "index.html").is_file())

    def test_links_to_the_series_at_its_permalink(self):
        # A stamp's permalinks put the series below /blog/series/ (#33).
        site = support.build(files={"config/_default/permalinks.yaml": "term:\n  series: /moved/series/:slugorcontentbasename/\n"})
        links = [link.attrs["href"] for link in site.page("/posts/series-one/").find("main").find_all("a")]
        self.assertEqual(links, ["/blog/moved/series/example-series/"] * 2)
        self.assertTrue((site.public / "moved" / "series" / "example-series" / "index.html").is_file())

    def test_names_the_position_and_the_series(self):
        text = self.site.page("/posts/series-two/").find("main").text()
        self.assertIn("Post 2 of 2 in the Series: Example series", text)


if __name__ == "__main__":
    unittest.main()

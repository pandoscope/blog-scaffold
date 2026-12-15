"""Dates of the bibliography, from CSL date parts that are numbers or strings, of any length (#4)."""

import json
import unittest

import support

CITATIONS = "/posts/citations/"


def page_citing(entry: dict) -> dict[str, str]:
    """Return the files of a post that cites `entry` and renders the bibliography."""
    page = f"---\ntitle: Dates\n---\n\n{{{{< citation key=\"{entry['id']}\" >}}}}\n\n{{{{< bibliography >}}}}\n"
    return {
        "content/posts/dates/index.md": page,
        "content/posts/dates/bibliography.json": json.dumps([entry]),
    }


def webpage(accessed: list, issued: list | None = None) -> dict:
    entry = {
        "id": "web",
        "type": "webpage",
        "title": "A Page",
        "URL": "https://example.org/a-page",
        "accessed": {"date-parts": [accessed]},
    }
    if issued is not None:
        entry["issued"] = {"date-parts": [issued]}
    return entry


class IssuedDateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = support.build().page(CITATIONS).find("section", "bibliography")

    def year(self, key):
        return self.section.find("li", id=f"ref-{key}").find(cls="year")

    def test_a_webpage_shows_its_full_date_from_numbers(self):
        year = self.year("web")
        self.assertEqual(year.attrs["datetime"], "2014-02-25")
        self.assertEqual(year.text(), "(2014, February 25).")

    def test_other_entries_show_the_year_from_a_string(self):
        year = self.year("journal")
        self.assertEqual(year.attrs["datetime"], "1948")
        self.assertEqual(year.text(), "(1948).")

    def test_an_entry_without_date_shows_no_date(self):
        self.assertEqual(self.year("report").text(), "(n.d.).")


class AccessedDateTest(unittest.TestCase):
    def accessed(self, parts):
        page = support.build(files=page_citing(webpage(parts))).page("/posts/dates/")
        return page.find("time", "accessed")

    def test_full_date_from_zero_padded_strings(self):
        accessed = self.accessed(["2025", "01", "06"])
        self.assertEqual(accessed.attrs["datetime"], "2025-01-06")
        self.assertEqual(accessed.text(), "Retrieved January 6, 2025, from")

    def test_year_and_month(self):
        accessed = self.accessed([2025, 3])
        self.assertEqual(accessed.attrs["datetime"], "2025-03")
        self.assertEqual(accessed.text(), "Retrieved March 2025, from")

    def test_year_only(self):
        accessed = self.accessed([2025])
        self.assertEqual(accessed.attrs["datetime"], "2025")
        self.assertEqual(accessed.text(), "Retrieved 2025, from")


class InvalidDateTest(unittest.TestCase):
    def test_a_month_outside_the_year_fails_the_build_naming_the_entry(self):
        output = support.failed_build(files=page_citing(webpage([2025, 1, 6], issued=[2014, 13, 25])))
        self.assertIn("month=13", output)
        self.assertIn('"web"', output)

    def test_month_zero_fails_the_build_naming_the_entry(self):
        output = support.failed_build(files=page_citing(webpage([2025, 1, 6], issued=[2014, 0, 25])))
        self.assertIn("month=0", output)
        self.assertIn('"web"', output)

    def test_day_zero_fails_the_build_naming_the_entry(self):
        output = support.failed_build(files=page_citing(webpage([2025, 1, 6], issued=[2014, 2, 0])))
        self.assertIn("day=0", output)
        self.assertIn('"web"', output)


if __name__ == "__main__":
    unittest.main()

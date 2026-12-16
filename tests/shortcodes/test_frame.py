"""The example site frames its pages with its own layouts, whatever layouts template/ adds (#4, #7)."""

import tempfile
import unittest
from pathlib import Path

import support


class FrameTest(unittest.TestCase):
    """The tests read a bibliography inside the site's <main>, which only the site's own layouts render."""

    def test_the_site_s_own_layouts_win_over_those_of_template(self):
        with tempfile.TemporaryDirectory() as work:
            support.run_hugo(Path(work))
            layouts = Path(work) / "site" / "layouts"
            for own in (support.SITE / "layouts").iterdir():
                with self.subTest(layout=own.name):
                    self.assertEqual((layouts / own.name).read_text(), own.read_text())

    def test_the_site_keeps_the_shortcodes_and_partials_of_template(self):
        with tempfile.TemporaryDirectory() as work:
            support.run_hugo(Path(work))
            layouts = Path(work) / "site" / "layouts"
            for name in ("_shortcodes/citation.html", "_partials/citations"):
                with self.subTest(layout=name):
                    self.assertTrue((layouts / name).exists(), f"{name} of template/ is missing from the site")

    def test_a_built_page_is_framed_by_the_site(self):
        page = support.build().page("/posts/citations/")
        self.assertEqual(len(page.find_all("main")), 1)


if __name__ == "__main__":
    unittest.main()

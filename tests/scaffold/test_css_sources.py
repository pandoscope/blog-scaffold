"""The CSS bundle of a stamp holds the utilities of the site's sources only: layouts, content, assets and the theme (#29).

Needs Copier, the pinned Hugo ($HUGO), npm and Go, as the reference build does.
"""

import unittest

from test_builds import BuildTestCase


def write_files(site, files: dict[str, str]) -> None:
    """Write each of `files`, a path below `site` mapped to its text, creating its folders."""
    for name, text in files.items():
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


class CssSourcesTest(BuildTestCase, unittest.TestCase):
    def bundle(self, files: dict[str, str], name: str = "stamp"):
        """Build a default stamp with `files` added; return the path of its CSS bundle."""
        site = self.build(lambda site: write_files(site, files), name)
        bundles = list((site / "public" / "css").glob("_entry.*.css"))
        self.assertEqual(len(bundles), 1, bundles)
        return bundles[0]

    def test_a_class_name_in_each_source_folder_is_in_the_bundle(self):
        css = self.bundle(
            {
                "content/notes/_index.md": "---\ntitle: Notes\n---\nA note: pt-[61px]\n",
                "content/notes/figure.json": '{"class": "pt-[62px]"}\n',
                "layouts/_partials/unused.html": "<p x-bind:class=\"open && 'pt-[63px]'\"></p>\n",
                "assets/js/note.ts": "export const note = 'pt-[64px]';\n",
                "hugo-blox/blox/community/note/block.html": "<p x-bind:class=\"open && 'pt-[65px]'\"></p>\n",
            }
        ).read_text()
        for size in range(61, 66):
            self.assertIn(f"padding-top:{size}px", css)

    def test_the_classes_of_the_themes_layouts_are_in_the_bundle(self):
        css = self.bundle({}).read_text()
        # layouts/_partials/page_author_card.html and the menus of modules/blox use them.
        for rule in [".items-center{", ".flex-col{", ".hidden{"]:
            self.assertIn(rule, css)

"""The sources of the citation shortcodes, and the guide README-citations.md (#4)."""

import json
import re
import unittest

import support

LAYOUTS = support.TEMPLATE / "layouts"
SHORTCODES = LAYOUTS / "_shortcodes"
GUIDE = support.TEMPLATE / "README-citations.md"
# Words before "shortcode" in the guide that are not the name of one.
NOT_NAMES = {"a", "the", "this", "each"}


def section(markdown: str, heading: str) -> str:
    """Return the text under `heading` up to the next heading of the same or a higher level."""
    level = heading.split(" ", 1)[0]
    start = markdown.index(f"\n{heading}\n")
    rest = markdown[start + len(heading) + 2 :]
    end = re.search(rf"^#{{1,{len(level)}}} ", rest, re.M)
    return rest[: end.start()] if end else rest


class StoreTest(unittest.TestCase):
    def test_no_layout_uses_the_deprecated_scratch(self):
        users = [path.relative_to(LAYOUTS).as_posix() for path in LAYOUTS.rglob("*.html") if ".Scratch" in path.read_text()]
        self.assertEqual(users, [])


class GuideTest(unittest.TestCase):
    def setUp(self):
        self.guide = GUIDE.read_text()

    def test_names_only_shortcodes_that_exist(self):
        called = re.findall(r"\{\{<\s*([\w-]+)", self.guide)
        named = re.findall(r"\b([a-z][\w-]*)`? shortcodes?\b", self.guide)
        names = sorted({name for name in called + named if name not in NOT_NAMES})
        missing = [name for name in names if not (SHORTCODES / f"{name}.html").is_file()]
        self.assertEqual(missing, [])

    def test_the_working_example_names_a_post_that_exists(self):
        example = section(self.guide, "### Working Example")
        posts = re.findall(r"`(content/posts/[\w-]+/)`", example)
        self.assertTrue(posts, "the working example names no post")
        # A post whose text depends on an answer of the scaffold is a Jinja template of its index.md (#7).
        sources = ["index.md", "index.md.jinja"]
        missing = [post for post in posts if not any((support.TEMPLATE / post / name).is_file() for name in sources)]
        self.assertEqual(missing, [])

    def test_the_working_example_cites_keys_of_that_post(self):
        example = section(self.guide, "### Working Example")
        post = re.search(r"`(content/posts/[\w-]+/)`", example).group(1)
        bibliography = json.loads((support.TEMPLATE / post / "bibliography.json").read_text())
        keys = re.findall(r'citation key="([^"]+)"', example)
        self.assertTrue(keys, "the working example cites no key")
        unknown = sorted(set(keys) - {entry["id"] for entry in bibliography})
        self.assertEqual(unknown, [])


if __name__ == "__main__":
    unittest.main()

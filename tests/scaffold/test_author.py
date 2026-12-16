"""The owner's author profile is derived from the answers, and each author has a page of their own (#7)."""

import re
import subprocess
import unittest

import support
from support import front_matter, top_level_keys, yaml_scalar

# The pages of the example content that name their author.
BYLINED = [
    "content/posts/example-post-part-one/index.md",
    "content/posts/example-post-part-two/index.md",
    "content/articles/claude-shannon/_index.md",
    "content/publications/example-thesis-2013/index.md",
]


def authors(text: str) -> list[str]:
    """Return the entries of `authors:` in the front matter of a Markdown page."""
    front, _ = front_matter(text)
    match = re.search(r"(?m)^authors:\n((?:  - .+\n?)+)", front)
    if not match:
        raise ValueError(f"No authors list in front={front[:200]!r}")
    return re.findall(r"  - (.+)", match.group(1))


class ProfileTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.site = self.stamp(blog_author="Pando Team", blog_sections=["projects", "publications"])

    def profile(self) -> str:
        return (self.site / "data" / "authors" / "pando-team.yaml").read_text()

    def test_the_profile_is_named_by_the_owner_and_keyed_by_its_slug(self):
        self.assertEqual(sorted(path.name for path in (self.site / "data" / "authors").iterdir()), ["pando-team.yaml"])
        self.assertEqual(yaml_scalar(self.profile(), "slug"), "pando-team")
        self.assertEqual(yaml_scalar(self.profile(), "name.display"), "Pando Team")
        self.assertEqual(yaml_scalar(self.profile(), "is_owner"), "true")

    def test_the_profile_holds_no_entry_that_fits_only_a_person(self):
        profile = self.profile()
        self.assertIsNone(yaml_scalar(profile, "name.given"))
        self.assertIsNone(yaml_scalar(profile, "name.family"))
        self.assertEqual([key for key in ["education", "experience"] if key in top_level_keys(profile)], [])

    def test_the_example_pages_name_the_owner_by_slug(self):
        for page in BYLINED:
            self.assertEqual(authors((self.site / page).read_text()), ["pando-team"], page)

    def test_the_home_biography_shows_the_owner_and_links_to_the_author_page(self):
        home = (self.site / "content" / "_index.md").read_text()
        self.assertIn("      username: pando-team\n", home)
        self.assertRegex(home, r"(?m)^        url: authors/pando-team/$")

    def test_the_author_pages_are_published(self):
        front, _ = front_matter((self.site / "content" / "authors" / "_index.md").read_text())
        self.assertNotIn("render: never", front)


class SlugTest(support.StampTestCase, unittest.TestCase):
    def slug(self, **answers) -> str:
        """Return the slug of the one author profile of a stamp rendered with `answers`, in a directory of its own."""
        site = self.stamp(f"stamp-{len(list(self.work.iterdir()))}", **answers)
        profiles = list((site / "data" / "authors").iterdir())
        self.assertEqual(len(profiles), 1, profiles)
        return yaml_scalar(profiles[0].read_text(), "slug")

    def test_the_slug_is_the_name_in_lower_case_with_hyphens(self):
        self.assertEqual(self.slug(blog_author="Pando"), "pando")
        self.assertEqual(self.slug(blog_author="  The Pando  Collective, Ltd. "), "the-pando-collective-ltd")

    def test_a_name_beyond_ascii_takes_the_slug_it_is_given(self):
        self.assertEqual(self.slug(blog_author="パンド", blog_author_slug="pando"), "pando")

    def test_refuses_a_name_beyond_ascii_without_a_slug(self):
        with self.assertRaises(support.StampError):
            self.stamp(blog_author="パンド")

    def test_refuses_a_slug_that_is_no_slug(self):
        with self.assertRaises(support.StampError):
            self.stamp(blog_author="パンド", blog_author_slug="Pando Team")


class NoInventedPersonTest(unittest.TestCase):
    def test_no_file_of_the_scaffold_names_the_old_example_person(self):
        files = subprocess.run(["git", "ls-files"], cwd=support.ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
        person = "Jane" + " Example"
        named = [name for name in files if (support.ROOT / name).is_file() and person in (support.ROOT / name).read_text(errors="replace")]
        self.assertEqual(named, [])


if __name__ == "__main__":
    unittest.main()

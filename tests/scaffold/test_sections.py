"""Posts, series and articles in every stamp; projects and publications by choice (#7)."""

import re
import unittest

import support

POSTS = ["content/posts/example-post-part-one/index.md", "content/posts/example-post-part-two/index.md"]


class DefaultSectionsTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.site = self.stamp()

    def text(self, name: str) -> str:
        return (self.site / name).read_text()

    def test_has_posts_series_and_articles(self):
        for section in ["posts", "series", "articles"]:
            self.assertTrue((self.site / "content" / section / "_index.md").is_file(), section)

    def test_has_no_projects_or_publications(self):
        for section in ["projects", "publications"]:
            self.assertFalse((self.site / "content" / section).exists(), section)

    def test_the_menu_names_no_projects(self):
        self.assertEqual(support.menu_names(self.text("config/_default/menus.yaml")), ["Home", "Blog", "Series"])

    def test_the_config_has_no_taxonomy_or_permalink_of_the_optional_sections(self):
        hugo = self.text("config/_default/hugo.yaml")
        self.assertNotRegex(hugo, r"(?m)^\s+project: projects$")
        self.assertNotRegex(hugo, r"(?m)^\s+publication_type: publication_types$")
        self.assertNotRegex(hugo, r"(?m)^\s+(projects|publications): '/")

    def test_the_example_posts_name_no_project(self):
        for post in POSTS:
            self.assertNotRegex(self.text(post), r"projects", post)

    def test_the_home_page_lists_no_publications(self):
        self.assertNotIn("publications", self.text("content/_index.md"))


class OptionalSectionsTest(support.StampTestCase, unittest.TestCase):
    def test_projects_bring_the_section_its_menu_entry_and_its_taxonomy(self):
        site = self.stamp(blog_sections=["projects"])
        self.assertTrue((site / "content" / "projects" / "example-project" / "_index.md").is_file())
        self.assertIn("Projects", support.menu_names((site / "config" / "_default" / "menus.yaml").read_text()))
        hugo = (site / "config" / "_default" / "hugo.yaml").read_text()
        self.assertRegex(hugo, r"(?m)^\s+project: projects$")
        self.assertRegex(hugo, r"(?m)^\s+projects: '/projects/:slug/'$")
        for post in POSTS:
            self.assertRegex((site / post).read_text(), r'relref "/projects/example-project/?"', post)

    def test_publications_bring_the_section_its_taxonomy_and_the_home_block(self):
        site = self.stamp(blog_sections=["publications"])
        self.assertTrue((site / "content" / "publications" / "example-thesis-2013" / "index.md").is_file())
        hugo = (site / "config" / "_default" / "hugo.yaml").read_text()
        self.assertRegex(hugo, r"(?m)^\s+publication_type: publication_types$")
        self.assertRegex(hugo, r"(?m)^\s+publications: '/publications/:slug/'$")
        home = (site / "content" / "_index.md").read_text()
        self.assertEqual(re.findall(r"(?m)^\s+- publications$", home), ["          - publications"])


if __name__ == "__main__":
    unittest.main()

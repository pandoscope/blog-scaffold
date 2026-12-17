"""Each of the five sections is a choice: posts, series and articles by default, projects and publications beside them (#7).

Series are refused without posts.
The example content and the home page name a section only where the stamp has it,
so no link points into a section that is off.
"""

import re
import unittest

import support

POSTS = ["content/posts/example-post-part-one/index.md", "content/posts/example-post-part-two/index.md"]

# A choice of sections for each case: none, each alone (series only with posts), the default, and every one.
CHOICES = [
    [],
    ["posts"],
    ["posts", "series"],
    ["articles"],
    ["projects"],
    ["publications"],
    ["posts", "articles", "projects"],
    support.DEFAULT_SECTIONS,
    support.ALL_SECTIONS,
]

# What names a section in the files of a stamp, by section.
REFERENCES = {
    section: [
        re.compile(rf"""(?:rel)?ref "/?{section}[/"]"""),
        re.compile(rf"(?m)^\s*(?:url|link): '?\.?/?{section}/"),
        re.compile(rf"(?m)^\s*- {section}$"),
    ]
    for section in support.ALL_SECTIONS
}
REFERENCES["series"] += [re.compile(r"\{\{< series-nav"), re.compile(r"(?m)^series:")]
REFERENCES["articles"] += [re.compile(r"\{\{< article ")]
REFERENCES["projects"] += [re.compile(r"(?m)^projects:")]
REFERENCES["publications"] += [re.compile(r"(?m)^publication_types:")]


def referenced_sections(site) -> dict[str, list[str]]:
    """Return, for each section that a file of `site` names, the files that name it.

    Reads the example content, the author profiles and the site's config: the files that link into a section.
    """
    found: dict[str, list[str]] = {}
    for top in ["content", "data", "config"]:
        for path in sorted((site / top).rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text()
            name = path.relative_to(site).as_posix()
            for section, patterns in REFERENCES.items():
                own = name.startswith(f"content/{section}/")
                if not own and any(pattern.search(text) for pattern in patterns):
                    found.setdefault(section, []).append(name)
    return found


class ChoiceTest(support.StampTestCase, unittest.TestCase):
    def test_the_question_offers_the_five_sections(self):
        question = support.COPIER_YML.read_text().split("\nblog_sections:\n", 1)[1].split("\n\n", 1)[0]
        choices = re.findall(r"(?m)^    - (\w+)$", question)
        self.assertEqual(choices, support.ALL_SECTIONS)

    def test_the_default_is_posts_series_and_articles(self):
        site = self.stamp()
        present = [section for section in support.ALL_SECTIONS if (site / "content" / section).is_dir()]
        self.assertEqual(present, ["posts", "series", "articles"])
        self.assertEqual(support.DEFAULT_SECTIONS, ["posts", "series", "articles"])

    def test_refuses_series_without_posts(self):
        with self.assertRaisesRegex(support.StampError, "Series need posts"):
            self.stamp(blog_sections=["series"])

    def test_refuses_series_and_articles_without_posts(self):
        with self.assertRaisesRegex(support.StampError, "Series need posts"):
            self.stamp(blog_sections=["series", "articles"])

    def test_each_section_that_is_off_leaves_no_folder(self):
        for choice in [[], ["articles"], ["posts", "series"]]:
            site = self.stamp("-".join(choice) or "none", blog_sections=choice)
            with self.subTest(choice=choice):
                present = [section for section in support.ALL_SECTIONS if (site / "content" / section).exists()]
                self.assertEqual(present, choice)


class NoLinkIntoAnOffSectionTest(support.StampTestCase, unittest.TestCase):
    def test_a_stamp_names_only_the_sections_it_has(self):
        for choice in CHOICES:
            site = self.stamp("-".join(choice) or "none", blog_sections=choice)
            with self.subTest(choice=choice):
                off = {section: files for section, files in referenced_sections(site).items() if section not in choice}
                self.assertEqual(off, {})

    def test_the_reference_patterns_find_each_section_where_every_one_is_on(self):
        site = self.stamp(blog_sections=support.ALL_SECTIONS)
        self.assertEqual(sorted(referenced_sections(site)), sorted(support.ALL_SECTIONS))


class MenuTest(support.StampTestCase, unittest.TestCase):
    def menu(self, choice):
        site = self.stamp("-".join(choice) or "none", blog_sections=choice)
        return support.menu_names((site / "config" / "_default" / "menus.yaml").read_text())

    def test_the_default_menu(self):
        self.assertEqual(self.menu(support.DEFAULT_SECTIONS), ["Home", "Blog", "Series"])

    def test_the_menu_of_every_section(self):
        self.assertEqual(self.menu(support.ALL_SECTIONS), ["Home", "Blog", "Series", "Projects"])

    def test_the_menu_of_no_section_is_home_alone(self):
        self.assertEqual(self.menu([]), ["Home"])

    def test_the_menu_entries_of_the_sections_name_their_pages_whose_routes_follow_the_plan(self):
        site = self.stamp("all", blog_sections=support.ALL_SECTIONS)
        menus = (site / "config" / "_default" / "menus.yaml").read_text()
        entries = dict(re.findall(r"(?m)^\s+- name: (.+)\n\s+pageRef: (\S+)$", menus))
        self.assertEqual(entries, {"Blog": "/posts", "Series": "/series", "Projects": "/projects"})
        self.assertNotRegex(menus, r"(?m)^\s+url: (?!/$)")


class ConfigTest(support.StampTestCase, unittest.TestCase):
    def hugo(self, choice):
        site = self.stamp("-".join(choice) or "none", blog_sections=choice)
        return (site / "config" / "_default" / "hugo.yaml").read_text()

    def test_no_section_brings_no_permalink_taxonomy_or_cascade_of_a_section(self):
        hugo = self.hugo([])
        self.assertNotRegex(hugo, r"(?m)^\s+(posts|series|articles|projects|publications): '/")
        self.assertNotRegex(hugo, r"(?m)^\s+(series: series|article: articles|project: projects|publication_type: publication_types)$")
        self.assertNotIn("path: /posts/**", hugo)

    def test_every_section_brings_its_permalink_taxonomy_and_cascade(self):
        hugo = self.hugo(support.ALL_SECTIONS)
        for line in ["series: series", "article: articles", "project: projects", "publication_type: publication_types"]:
            self.assertRegex(hugo, rf"(?m)^\s+{line}$")
        self.assertIn("path: /posts/**", hugo)

    def test_the_permalinks_render_the_route_plan(self):
        hugo = self.hugo(support.ALL_SECTIONS)
        expected = {
            "permalinks.page.posts": "/blog/:slug/",
            "permalinks.section.posts": "/blog/",
            "permalinks.taxonomy.series": "/blog/series/",
            "permalinks.term.series": "/blog/series/:slugorcontentbasename/",
            "permalinks.taxonomy.articles": "/kb/articles/",
            "permalinks.term.articles": "/kb/articles/:slugorcontentbasename/",
            "permalinks.authors": "/authors/:slug/",
            "permalinks.tags": "/tags/:slug/",
            "permalinks.projects": "/projects/:slug/",
            "permalinks.publications": "/publications/:slug/",
        }
        self.assertEqual({key: support.yaml_scalar(hugo, key) for key in expected}, expected)

    def test_the_site_has_no_categories(self):
        # /categories/ is no route of the plan (#33).
        hugo = self.hugo(support.ALL_SECTIONS)
        self.assertNotRegex(hugo, r"(?m)^\s+(category: categories|categories: )")

    def test_the_author_profile_links_the_feed_of_the_posts_only_with_posts(self):
        with_posts = self.stamp("with", blog_sections=["posts"])
        without = self.stamp("without", blog_sections=["articles"])
        self.assertIn("url: ./blog/index.xml", (with_posts / "data" / "authors" / "pando.yaml").read_text())
        self.assertNotIn("index.xml", (without / "data" / "authors" / "pando.yaml").read_text())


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

    def test_the_example_posts_name_no_project(self):
        for post in POSTS:
            self.assertNotRegex(self.text(post), r"projects", post)

    def test_the_example_posts_open_the_series_and_link_an_article(self):
        for post in POSTS:
            self.assertIn("{{< series-nav >}}", self.text(post), post)
        self.assertIn('{{< article "Claude Shannon" >}}', self.text(POSTS[0]))

    def test_the_home_page_lists_no_publications(self):
        self.assertNotIn("publications", self.text("content/_index.md"))


class OptionalSectionsTest(support.StampTestCase, unittest.TestCase):
    def test_projects_bring_the_section_its_menu_entry_and_its_taxonomy(self):
        site = self.stamp(blog_sections=[*support.DEFAULT_SECTIONS, "projects"])
        self.assertTrue((site / "content" / "projects" / "example-project" / "_index.md").is_file())
        self.assertIn("Projects", support.menu_names((site / "config" / "_default" / "menus.yaml").read_text()))
        hugo = (site / "config" / "_default" / "hugo.yaml").read_text()
        self.assertRegex(hugo, r"(?m)^\s+project: projects$")
        self.assertRegex(hugo, r"(?m)^\s+projects: '/projects/:slug/'$")
        for post in POSTS:
            self.assertRegex((site / post).read_text(), r'relref "/projects/example-project/?"', post)

    def test_publications_bring_the_section_its_taxonomy_and_the_home_block(self):
        site = self.stamp(blog_sections=[*support.DEFAULT_SECTIONS, "publications"])
        self.assertTrue((site / "content" / "publications" / "example-thesis-2013" / "index.md").is_file())
        hugo = (site / "config" / "_default" / "hugo.yaml").read_text()
        self.assertRegex(hugo, r"(?m)^\s+publication_type: publication_types$")
        self.assertRegex(hugo, r"(?m)^\s+publications: '/publications/:slug/'$")
        home = (site / "content" / "_index.md").read_text()
        self.assertEqual(re.findall(r"(?m)^\s+- publications$", home), ["          - publications"])


class HomeTest(support.StampTestCase, unittest.TestCase):
    def home(self, choice):
        return (self.stamp("-".join(choice) or "none", blog_sections=choice) / "content" / "_index.md").read_text()

    def test_without_posts_the_home_page_is_the_biography(self):
        home = self.home([])
        self.assertEqual(re.findall(r"(?m)^  - block: (\S+)$", home), ["resume-biography-3"])

    def test_with_posts_the_home_page_introduces_the_example_posts(self):
        home = self.home(["posts"])
        self.assertEqual(re.findall(r"(?m)^  - block: (\S+)$", home), ["resume-biography-3", "markdown"])
        self.assertIn('{{% relref "/posts/example-post-part-one" %}}', home)
        self.assertNotIn("series", home)

    def test_with_series_the_home_page_names_the_series(self):
        self.assertIn("opens a short series", self.home(["posts", "series"]))


if __name__ == "__main__":
    unittest.main()

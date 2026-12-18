"""The links of a build keep to the route plan (#33)."""

import re
import shutil
import tempfile
import unittest
from pathlib import Path

import support
from hugo_fixture import build_sources_fixture
from routes import internal_path, route_of, stray_links
from stamp import built_stamp_under_test

SITE = "https://example.org/"
DEFAULT_SECTIONS = ["posts", "series", "articles"]


def stamp_sections(stamp: Path) -> list[str]:
    """Return the answer blog_sections of `stamp`, from its answers file, as Copier writes the list.

    Errors:
        ValueError naming the file when it holds no blog_sections list.
    """
    answers = stamp / ".copier-answers.blog.yml"
    match = re.search(r"^blog_sections:\n((?:[ \t]*- .*\n)*)", answers.read_text(), re.M)
    if match is None:
        raise ValueError(f"No blog_sections list in answers={answers}")
    return re.findall(r"- (\S+)", match.group(1))


class RouteOfTest(unittest.TestCase):
    def test_a_page_is_its_own_route(self):
        self.assertEqual(route_of("/blog/a/"), "/blog/a/")

    def test_a_feed_is_the_route_of_its_list(self):
        self.assertEqual(route_of("/blog/index.xml"), "/blog/")

    def test_a_file_of_a_page_is_the_route_of_the_page(self):
        self.assertEqual(route_of("/blog/a/plot.png"), "/blog/a/")

    def test_a_file_of_the_root_is_its_own_route(self):
        self.assertEqual(route_of("/llms.txt"), "/llms.txt")

    def test_a_path_without_its_slash_is_the_route_with_it(self):
        self.assertEqual(route_of("/blog"), "/blog/")

    def test_a_page_of_a_list_is_the_route_of_the_list(self):
        self.assertEqual(route_of("/blog/series/page/2/"), "/blog/series/")

    def test_a_file_of_the_theme_is_no_route(self):
        for path in ("/css/site.css", "/js/a.js", "/media/icon.png", "/dist/lib/x.js", "/pagefind/ui.js", "/404.html"):
            with self.subTest(path=path):
                self.assertIsNone(route_of(path))


class InternalPathTest(unittest.TestCase):
    def test_an_absolute_link_to_the_site_gives_its_path(self):
        self.assertEqual(internal_path("https://example.org/blog/a/#x", SITE), "/blog/a/")

    def test_a_root_relative_link_gives_its_path(self):
        self.assertEqual(internal_path("/blog/?q=1", SITE), "/blog/")

    def test_a_link_elsewhere_gives_none(self):
        for link in ("https://other.example/posts/", "mailto:a@example.org", "#top", "//cdn.example/x.js", "width=device-width"):
            with self.subTest(link=link):
                self.assertIsNone(internal_path(link, SITE))

    def test_the_path_is_below_the_base_path(self):
        self.assertEqual(internal_path("/blog/posts/a/", "https://example.org/blog/"), "/posts/a/")
        self.assertIsNone(internal_path("/elsewhere/", "https://example.org/blog/"))


class StrayLinksTest(unittest.TestCase):
    def setUp(self):
        self.public = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.public, ignore_errors=True)

    def write(self, name, text):
        path = self.public / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def stray(self, sections=DEFAULT_SECTIONS):
        return stray_links(self.public, SITE, sections)

    def test_every_route_of_the_plan_keeps_to_it(self):
        links = [
            "/",
            "/blog/",
            "/blog/index.xml",
            "/blog/a--id/",
            "/blog/series/",
            "/blog/series/example-series/",
            "/kb/articles/claude-shannon/",
            "/docs/",
            "/docs/tool/guide/install/",
            "/docs/glossary/",
            "/docs/glossary/pando/",
            "/tags/example/",
            "/authors/pando/",
            "/llms.txt",
            "/robots.txt",
            "/sitemap.xml",
            "/css/site.css",
        ]
        self.write("index.html", "".join(f'<a href="{link}">x</a>' for link in links))
        self.assertEqual(self.stray(), [])

    def test_a_link_to_an_old_route_is_stray(self):
        for link in ("/posts/", "/posts/index.xml", "/series/", "/articles/claude-shannon/", "/categories/"):
            with self.subTest(link=link):
                self.write("index.html", f"<a href={link}>x</a>")
                self.assertEqual(self.stray(), [f"index.html: {link} (route {route_of(link)})"])

    def test_the_page_of_a_source_s_glossary_md_keeps_to_the_plan(self):
        # A file glossary.md is a page of its source (#39), with its files below it, as any other page of its source.
        page = '<a href="/docs/tool/glossary/">x</a><img src="/docs/tool/glossary/plot.png"><img src="/docs/tool/glossary/img/plot.png">'
        self.write("docs/tool/index.html", page)
        self.assertEqual(self.stray(), [])

    def test_a_route_below_a_source_s_glossary_keeps_to_the_plan(self):
        # The old glossary pages of a source, /docs/<repo>/glossary/<term>/, are left to the self-healing links (#39).
        self.write("docs/tool/index.html", '<a href="/docs/tool/glossary/pando/">x</a><a href="/docs/tool/glossary/a/b/">y</a>')
        self.assertEqual(self.stray(), [])

    def test_the_series_list_is_no_post_but_a_route_of_its_own(self):
        self.write("index.html", '<a href="/blog/series/">x</a>')
        self.assertEqual(self.stray(), [])

    def test_projects_and_publications_keep_their_routes_when_chosen(self):
        self.write("index.html", '<a href="/projects/p/">x</a><a href="/publications/p/">y</a><a href="/publication_types/thesis/">z</a>')
        self.assertEqual(len(self.stray()), 3)
        self.assertEqual(self.stray(DEFAULT_SECTIONS + ["projects", "publications"]), [])

    def test_the_sitemap_llms_txt_robots_txt_and_a_refresh_are_read(self):
        self.write("sitemap.xml", "<urlset><url><loc>https://example.org/posts/</loc></url></urlset>")
        self.write("llms.txt", "- [A post](https://example.org/series/a/): text\n")
        self.write("robots.txt", "User-agent: *\nSitemap: https://example.org/articles/sitemap.xml\n")
        self.write("page/1/index.html", '<meta http-equiv=refresh content="0; url=https://example.org/posts/">')
        self.assertEqual(len(self.stray()), 4)

    def test_a_link_elsewhere_is_not_read(self):
        self.write("index.html", '<a href="https://other.example/posts/">x</a><a href="#posts">y</a>')
        self.assertEqual(self.stray(), [])

    def test_a_page_relative_link_to_an_old_route_is_stray(self):
        # The author page's feed link of the first stamp (#33), and a link that climbs out of a post (#39).
        self.write("index.html", '<a href="./posts/index.xml">x</a>')
        self.write("blog/a/index.html", '<a href="../../series/">x</a>')
        self.assertEqual(
            self.stray(), ["blog/a/index.html: ../../series/ (route /series/)", "index.html: ./posts/index.xml (route /posts/)"]
        )

    def test_a_page_relative_link_resolves_against_the_page_that_holds_it(self):
        self.write("authors/pando/index.html", '<a href="posts/">x</a>')
        self.assertEqual(self.stray(), ["authors/pando/index.html: posts/ (route /authors/pando/posts/)"])

    def test_a_page_relative_link_inside_the_plan_keeps_to_it(self):
        page = '<a href="../b/">x</a><a href="../">y</a><img src="plot.png"><a href="#top">z</a><a href="?page=2">q</a>'
        self.write("blog/a/index.html", page)
        self.assertEqual(self.stray(), [])

    def test_a_relative_link_under_a_base_path_resolves_below_it(self):
        self.write("authors/pando/index.html", '<a href="../../posts/index.xml">x</a>')
        stray = stray_links(self.public, "https://example.org/site/", DEFAULT_SECTIONS)
        self.assertEqual(stray, ["authors/pando/index.html: ../../posts/index.xml (route /posts/)"])

    def test_a_content_value_that_is_no_url_is_not_read(self):
        self.write("index.html", '<meta name="description" content="Notes on posts and series"><meta name="viewport" content="width=device-width">')
        self.assertEqual(self.stray(), [])


# The docs pages of the fixture render their HTML, as a stamp's do, so the route test reads their links.
DOCS_HTML_LAYOUTS = {"docs/single.html": "{{ .Content }}\n", "docs/list.html": "{{ .Content }}\n"}

# A source whose glossary.md shows an image from a subfolder of its docs folder.
GLOSSARY_IMAGE_SOURCE = {"name": "tool", "title": "Tool", "repo_url": "https://forge.example/acme/tool", "branch": "main", "dir": "docs"}
GLOSSARY_IMAGE_TREE = {
    "tool/docs/README.md": "# Tool\n\nSee [the words](glossary.md).\n",
    "tool/docs/glossary.md": "# Words\n\n![A plot](img/plot.png)\n",
    "tool/docs/img/plot.png": "png",
}


class GlossaryFileBuildTest(unittest.TestCase):
    """The build of a docs source whose glossary.md shows an image from a subfolder keeps to the route plan (#39)."""

    @classmethod
    def setUpClass(cls):
        result, out = build_sources_fixture([GLOSSARY_IMAGE_SOURCE], GLOSSARY_IMAGE_TREE, layouts=DOCS_HTML_LAYOUTS)
        if result.returncode != 0:
            raise AssertionError(f"The fixture failed to build:\n{result.stdout}{result.stderr}")
        cls.out = out

    def test_the_page_shows_the_image_below_it(self):
        self.assertIn('<img src="img/plot.png" alt="A plot">', (self.out / "docs/tool/glossary/index.html").read_text())
        self.assertTrue((self.out / "docs/tool/glossary/img/plot.png").is_file())

    def test_every_link_of_the_build_keeps_to_the_plan(self):
        self.assertEqual(stray_links(self.out, SITE, DEFAULT_SECTIONS), [])


@unittest.skipUnless(built_stamp_under_test(), "reads the build of the stamp that $STAMP names (#10)")
class BuiltStampTest(unittest.TestCase):
    """The build of the stamp that $STAMP names keeps to the route plan."""

    def setUp(self):
        self.stamp = built_stamp_under_test()
        self.sections = stamp_sections(self.stamp)

    def test_every_link_of_the_build_keeps_to_the_plan(self):
        stray = stray_links(self.stamp / "public", support.base_url(self.stamp), self.sections)
        self.assertEqual(stray, [], "\n".join(stray))

    def test_the_posts_series_and_articles_stand_at_their_routes(self):
        public = self.stamp / "public"
        expected = {"posts": "blog/index.html", "series": "blog/series/index.html", "articles": "kb/articles/index.html"}
        for section, page in expected.items():
            if section in self.sections:
                with self.subTest(section=section):
                    self.assertTrue((public / page).is_file(), page)


if __name__ == "__main__":
    unittest.main()

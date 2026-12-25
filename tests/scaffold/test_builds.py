"""A stamp builds into a working blog with the pinned Hugo, and its self-healing links validate (#7).

Needs Copier, the pinned Hugo ($HUGO), npm and Go, as the reference build does.
"""

import base64
import json
import os
import re
import subprocess
import unittest

import support
from build import check_hugo, find_hugo, find_npm, pinned_hugo_version
from extract import jsonld


def run(command: list[str], cwd, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, env={**os.environ, **(env or {})}
    )


def add_security_per_language(site):
    """Give each language of a stamp of en-us and de-de its own params.hugoblox.security, so that their _headers differ."""
    languages = site / "config" / "_default" / "languages.yaml"
    text = languages.read_text()
    for weight, security in [("1", """csp: {policy: "default-src 'self'"}"""), ("2", "frame_options: deny")]:
        line = f"  weight: {weight}\n"
        if line not in text:
            raise ValueError(f"No line={line!r} in languages={languages}")
        text = text.replace(line, f"{line}  params: {{hugoblox: {{security: {{{security}}}}}}}\n")
    languages.write_text(text)


class BuildTestCase(support.StampTestCase):
    def build(self, prepare=None, name="stamp", env=None, **answers):
        """Render a stamp with `answers`, install its packages and run its `npm run build` with the pinned Hugo; return the stamp.

        `prepare`, when given, is called with the stamp's directory before the build, to add pages of a test.
        `name` names the stamp's directory, so that one test can build several stamps.
        `env`, when given, holds variables set for the build on top of this process's environment.
        """
        site, result = self.run_build(prepare, name, env, **answers)
        self.assertEqual(result.returncode, 0, f"npm run build failed in a stamp of {answers}:\n{result.stdout}{result.stderr}")
        return site

    def failed_build(self, prepare=None, name="stamp", **answers) -> str:
        """Build a stamp as `build` does, expecting `npm run build` to fail; return its output."""
        _, result = self.run_build(prepare, name, None, **answers)
        self.assertNotEqual(result.returncode, 0, f"npm run build passed in a stamp of {answers}:\n{result.stdout}")
        return result.stdout + result.stderr

    def run_build(self, prepare, name, env, **answers):
        """Render a stamp, install its packages and run its `npm run build` under `env`; return the stamp and the build's process."""
        site = self.stamp(name, **answers)
        if prepare:
            prepare(site)
        hugo = find_hugo(None)
        check_hugo(hugo, pinned_hugo_version(support.TEMPLATE))
        npm = find_npm(None)
        path = {"PATH": f"{os.path.dirname(hugo)}{os.pathsep}{os.environ['PATH']}"}
        install = run([npm, "ci", "--no-audit", "--no-fund"], site, path)
        self.assertEqual(install.returncode, 0, f"npm ci failed in a stamp of {answers}:\n{install.stdout}{install.stderr}")
        return site, run([npm, "run", "build"], site, {**(env or {}), **path})


class DefaultBuildTest(BuildTestCase, unittest.TestCase):
    def test_the_default_stamp_builds_and_validates(self):
        site = self.build()
        public = site / "public"
        # The posts, the series and the articles at their routes of the plan (#33).
        for page in ["index.html", "blog/index.html", "blog/series/index.html", "kb/articles/index.html", "purls.json", "_redirects"]:
            self.assertTrue((public / page).is_file(), page)
        self.assertFalse((public / "projects").exists())
        self.assertFalse((public / "publications").exists())

    def test_the_bylines_and_the_home_biography_link_to_the_page_of_the_author(self):
        public = self.build() / "public"
        self.assertTrue((public / "authors" / "pando" / "index.html").is_file())
        posts = [path for path in (public / "blog").iterdir() if path.name.startswith("example-post-part-one")]
        self.assertEqual(len(posts), 1, posts)
        for page in [public / "index.html", posts[0] / "index.html"]:
            # The build is minified: an attribute value without spaces carries no quotes.
            self.assertRegex(page.read_text(), r'href="?/authors/pando/[" >]', page)


def commit_stamp(site):
    """Make the stamp a git repository that holds every file its .gitignore leaves in, as a new blog commits it."""
    # core.excludesFile is off, so that the stamp's own .gitignore alone decides what git ignores.
    git = ["git", "-C", str(site), "-c", "core.excludesFile=/dev/null", "-c", "user.name=Test", "-c", "user.email=test@example.org"]
    for command in (["init", "--quiet", "--initial-branch", "main"], ["add", "."], ["commit", "--quiet", "-m", "stamp"]):
        subprocess.run([*git, *command], check=True, capture_output=True, text=True)


class CleanTreeBuildTest(BuildTestCase, unittest.TestCase):
    """A build leaves nothing in the stamp's working tree that git reports (#31)."""

    @unittest.expectedFailure
    def test_git_status_is_empty_after_the_build_of_a_fresh_stamp(self):
        site = self.build(commit_stamp)
        status = subprocess.run(
            ["git", "-C", str(site), "-c", "core.excludesFile=/dev/null", "status", "--porcelain", "--untracked-files=all"],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(status.stdout, "")


class UnknownAuthorBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_page_that_names_an_author_without_a_page_fails_the_build_with_the_page_and_the_slug(self):
        def add_page(site):
            post = site / "content" / "posts" / "misspelled-author"
            post.mkdir(parents=True)
            (post / "index.md").write_text("---\ntitle: Misspelled author\ndate: 2024-01-01\nauthors:\n  - pando\n  - pandoo\n---\n\nText.\n")

        output = self.failed_build(add_page)
        self.assertIn('content/posts/misspelled-author/index.md names the author "pandoo" in authors', output)
        self.assertIn("no author's page", output)
        self.assertNotIn('the author "pando" in authors', output)


class ReservedSlugBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_post_with_the_slug_series_fails_the_build_naming_the_page(self):
        # /blog/series/ is the series list (#33). A post without a slug takes its title's.
        def add_page(site):
            post = site / "content" / "posts" / "series"
            post.mkdir(parents=True)
            (post / "index.md").write_text("---\ntitle: Series\ndate: 2024-01-01\n---\n\nText.\n")

        output = self.failed_build(add_page)
        self.assertIn("content/posts/series/index.md", output)
        self.assertIn("/blog/series/", output)

    def test_a_post_whose_slug_names_series_fails_the_build(self):
        def add_page(site):
            post = site / "content" / "posts" / "about"
            post.mkdir(parents=True)
            (post / "index.md").write_text("---\ntitle: About\ndate: 2024-01-01\nslug: Series\n---\n\nText.\n")

        self.assertIn("content/posts/about/index.md", self.failed_build(add_page, blog_sections=["posts"]))

    def test_a_post_whose_human_slug_is_series_fails_the_build(self):
        # The slug scheme of generate-ids (#39): the human slug in params.purl.slug, the route's slug <slug>--<id>.
        def add_page(site):
            post = site / "content" / "posts" / "about"
            post.mkdir(parents=True)
            front_matter = "title: About\ndate: 2024-01-01\nparams:\n  purl:\n    slug: series\n    id: 73serie5x\nslug: series--73serie5x\n"
            (post / "index.md").write_text(f"---\n{front_matter}---\n\nText.\n")

        output = self.failed_build(add_page)
        self.assertIn("content/posts/about/index.md", output)
        self.assertIn("/blog/series/", output)


class AddressBuildTest(BuildTestCase, unittest.TestCase):
    def test_the_address_names_the_owner_of_the_author_profile(self):
        def add_page(site):
            (site / "content" / "address.md").write_text("---\ntitle: Address\n---\n\n{{< protected-address >}}\n")

        page = (self.build(add_page, blog_author="Pando Collective") / "public" / "address" / "index.html").read_text()
        self.assertIn("Pando Collective<br>", page)


def authors_of(public, route: str) -> list[dict]:
    """Return the author of each JSON-LD block that names one, on the built pages under `route` of `public`."""
    pages = [json.loads(blocks) for name, blocks in jsonld(public).items() if name.startswith(f"jsonld/{route}/")]
    return [block["author"] for blocks in pages for block in blocks if "author" in block]


def add_project_page(site):
    """Add a project that is a page of its own to the stamp.

    The example project is a term page, which modules/blox types as a collection, without an author.
    """
    page = site / "content" / "projects" / "a-tool"
    page.mkdir(parents=True)
    (page / "index.md").write_text("---\ntitle: A tool\ndate: 2024-01-01\n---\n\nText.\n")


class AuthorTypeBuildTest(BuildTestCase, unittest.TestCase):
    """The JSON-LD types the author of a post, a project and a publication by the site's identity type (#28)."""

    def assert_authors(self, expected: dict, **answers):
        """Build a stamp of every section with `answers`; assert that each section's articles name `expected` as their author."""
        public = self.build(add_project_page, blog_sections=support.ALL_SECTIONS, **answers) / "public"
        for route in ["blog", "projects", "publications"]:
            with self.subTest(route=route):
                authors = authors_of(public, route)
                self.assertNotEqual(authors, [])
                self.assertEqual(authors, [expected] * len(authors))

    def test_the_author_of_an_organisation_is_an_organization(self):
        author = {"@type": "Organization", "name": "Pando Collective"}
        self.assert_authors(author, blog_author="Pando Collective", blog_identity_type="organization")

    def test_the_author_of_a_person_is_a_person(self):
        self.assert_authors({"@type": "Person", "name": "Pando"}, blog_identity_type="person")


class FunctionPackageTest(support.StampTestCase, unittest.TestCase):
    def test_npm_ci_installs_the_function_package_of_a_netlify_stamp(self):
        functions = self.stamp(blog_hosting="netlify") / "netlify"
        result = run([find_npm(None), "ci", "--no-audit", "--no-fund"], functions)
        self.assertEqual(result.returncode, 0, f"npm ci failed in netlify/ of a Netlify stamp:\n{result.stdout}{result.stderr}")
        self.assertTrue((functions / "node_modules" / "@netlify" / "functions" / "package.json").is_file())


# The route of each section of blog_sections, by the route plan (#33).
ROUTES = {"posts": "blog", "series": "blog/series", "articles": "kb/articles", "projects": "projects", "publications": "publications"}


def links_into(public, sections) -> list[str]:
    """Return "<file>: <section>" for each page or feed of `public` that links into the route of one of `sections`."""
    found = []
    for path in sorted(public.rglob("*")):
        if path.suffix not in (".html", ".xml", ".txt") or not path.is_file():
            continue
        text = path.read_text()
        for section in sections:
            if re.search(rf"""(?:href=|src=|<loc>|<link>|\]\()["']?(?:https://example\.org)?/{ROUTES[section]}/""", text):
                found.append(f"{path.relative_to(public).as_posix()}: {section}")
    return found


def broken_links(public, page: str) -> list[str]:
    """Return each link of the built `page` to a path of the site that `public` has no file for."""
    html = (public / page).read_text()
    broken = []
    for target in re.findall(r"""(?:href|src)=["']?(/[^"' >#?]*)""", html):
        path = public / target.lstrip("/")
        if not (path.is_file() or (path / "index.html").is_file()):
            broken.append(target)
    return broken


class SectionBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_stamp_with_no_section_builds_and_validates(self):
        site = self.build(blog_sections=[])
        public = site / "public"
        self.assertIn("A short biography goes here.", (public / "index.html").read_text())
        self.assertEqual(broken_links(public, "index.html"), [])
        self.assertEqual([section for section in support.ALL_SECTIONS if (public / ROUTES[section]).exists()], [])
        self.assertTrue((site / "content" / "privacy.md").is_file())
        self.assertTrue((site / "content" / "imprint.md").is_file())
        self.assertFalse((public / "docs").exists())
        self.assertEqual(links_into(public, support.ALL_SECTIONS), [])

    def test_a_stamp_with_no_section_and_the_docs_builds_and_validates(self):
        public = self.build(blog_sections=[], blog_docs=True) / "public"
        self.assertTrue((public / "docs" / "index.html").is_file())
        self.assertEqual([section for section in support.ALL_SECTIONS if (public / ROUTES[section]).exists()], [])
        self.assertEqual(links_into(public, support.ALL_SECTIONS), [])
        self.assertNotIn("## Posts", (public / "llms.txt").read_text())

    def test_each_section_alone_builds_and_validates(self):
        for choice in [["posts"], ["articles"], ["projects"], ["publications"]]:
            with self.subTest(choice=choice):
                public = self.build(name=choice[0], blog_sections=choice) / "public"
                self.assertTrue((public / ROUTES[choice[0]] / "index.html").is_file())
                self.assertEqual(broken_links(public, "index.html"), [])
                off = [section for section in support.ALL_SECTIONS if section not in choice]
                self.assertEqual(links_into(public, off), [])

    def test_posts_and_series_without_articles_build_and_validate(self):
        public = self.build(blog_sections=["posts", "series"]) / "public"
        self.assertTrue((public / "blog" / "series" / "example-series" / "index.html").is_file())
        self.assertEqual(links_into(public, ["articles", "projects", "publications"]), [])


class PublicationsBlockBuildTest(BuildTestCase, unittest.TestCase):
    """The home page's publications block lists the featured publications (#15)."""

    def test_the_block_lists_the_featured_thesis_with_a_link_to_its_page(self):
        site, result = self.run_build(None, "stamp", None, blog_sections=["publications"])
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertNotIn("Failed to locate view", output)
        home = (site / "public" / "index.html").read_text()
        # The build is minified: an attribute value without spaces carries no quotes.
        block = re.search(r'<section id="?publications[" ].*?</section>', home, re.S)
        self.assertIsNotNone(block, home)
        self.assertIn("An Example Thesis", block.group(0))
        self.assertRegex(block.group(0), r'href="?/publications/example-thesis-2013--10\.5555-example\.12345678/[" >]')


# A PNG image of one pixel.
PIXEL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")

# An image of one pixel of each type that the docs section publishes beside PNG, JPEG, GIF, SVG and WebP;
# Hugo processes BMP and TIFF, so theirs are real images, and copies the others as they are.
IMAGES = {
    "banner.avif": b"avif",
    "diagram.bmp": base64.b64decode("Qk06AAAAAAAAADYAAAAoAAAAAQAAAAEAAAABABgAAAAAAAQAAADEDgAAxA4AAAAAAAAAAAAAAID/AA=="),
    "scan.tiff": base64.b64decode(
        "SUkqAAgAAAAKAAABBAABAAAAAQAAAAEBBAABAAAAAQAAAAIBAwADAAAAhgAAAAMBAwABAAAAAQAAAAYBAwABAAAAAgAAABEBBAABAAAAjAAAABUB"
        "AwABAAAAAwAAABYBBAABAAAAAQAAABcBBAABAAAAAwAAABwBAwABAAAAAQAAAAAAAAAIAAgACAD/gAA="
    ),
    "favicon.ico": base64.b64decode(
        "AAABAAEAAQEAAAAAIABFAAAAFgAAAIlQTkcNChoKAAAADUlIRFIAAAABAAAAAQgCAAAAkHdT3gAAAAxJREFUeJxj+N/AAAAEAQGAxSoYXQAAAABJRU5ErkJggg=="
    ),
    "photo.heic": b"heic",
}


def docs_repository(directory, files: dict[str, str | bytes]):
    """Create a git repository in `directory` whose branch main holds `files`, path mapped to text or bytes; return its file:// URL."""
    for name, content in files.items():
        (directory / name).parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            (directory / name).write_bytes(content)
        else:
            (directory / name).write_text(content)
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.org"]
    for command in (["init", "--quiet", "--initial-branch", "main"], ["add", "."], [*identity, "commit", "--quiet", "-m", "docs"]):
        subprocess.run(["git", "-C", str(directory), *command], check=True, capture_output=True, text=True)
    return directory.as_uri()


class DocsSourceBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_stamp_with_a_docs_source_fetches_it_and_builds_its_pages(self):
        repo_url = docs_repository(
            self.work / "tool",
            {"docs/README.md": "# Tool docs\n\nThe docs of the tool.\n", "docs/guide/install.md": "# Install\n\nRun it.\n"},
        )
        source = {"name": "tool", "title": "Tool", "repo_url": repo_url, "branch": "main", "dir": "docs"}
        public = self.build(blog_docs=True, blog_docs_sources=[source]) / "public"
        self.assertIn("The docs of the tool.", (public / "docs" / "tool" / "index.html").read_text())
        self.assertTrue((public / "docs" / "tool" / "guide" / "install" / "index.html").is_file())
        self.assertEqual(broken_links(public, "docs/tool/guide/install/index.html"), [])


    def test_a_page_shows_an_image_of_a_folder_above_its_own(self):
        repo_url = docs_repository(
            self.work / "tool",
            {"docs/README.md": "# Tool docs\n", "docs/img/plot.png": PIXEL, "docs/guide/install.md": "# Install\n\n![A plot](../img/plot.png)\n"},
        )
        source = {"name": "tool", "title": "Tool", "repo_url": repo_url, "branch": "main", "dir": "docs"}
        public = self.build(blog_docs=True, blog_docs_sources=[source]) / "public"
        html = (public / "docs" / "tool" / "guide" / "install" / "index.html").read_text()
        images = re.findall(r"""<img[^>]*\ssrc=["']?([^"' >]+)""", html)
        self.assertNotEqual(images, [], html)
        for src in images:
            self.assertTrue(src.startswith("/") and (public / src.lstrip("/")).is_file(), src)


    def test_a_page_shows_an_image_of_each_published_type(self):
        files = {f"docs/img/{name}": content for name, content in IMAGES.items()}
        body = "".join(f"![{name}](img/{name})\n\n" for name in IMAGES)
        repo_url = docs_repository(self.work / "tool", {**files, "docs/README.md": f"# Tool docs\n\n{body}"})
        source = {"name": "tool", "title": "Tool", "repo_url": repo_url, "branch": "main", "dir": "docs"}
        public = self.build(blog_docs=True, blog_docs_sources=[source]) / "public"
        html = (public / "docs" / "tool" / "index.html").read_text()
        images = re.findall(r"""<img[^>]*\ssrc=["']?(/docs/tool/[^"' >]+)""", html)
        self.assertEqual(len(images), len(IMAGES), html)
        for src in images:
            self.assertTrue((public / src.lstrip("/")).is_file(), src)


class StaticBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_static_stamp_builds_and_validates_without_netlify_files(self):
        public = self.build(blog_hosting="static") / "public"
        self.assertTrue((public / "purls.json").is_file())
        self.assertFalse((public / "_redirects").exists())
        self.assertFalse((public / "_headers").exists())

    def test_a_static_stamp_builds_the_search_index(self):
        public = self.build(blog_hosting="static") / "public"
        self.assertTrue((public / "pagefind" / "pagefind.js").is_file())
        self.assertTrue((public / "pagefind" / "pagefind-entry.json").is_file())


class LanguagesBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_stamp_with_two_languages_builds_and_validates(self):
        public = self.build(blog_languages="en-us, de-de") / "public"
        self.assertTrue((public / "index.html").is_file())
        self.assertTrue((public / "de" / "index.html").is_file())

    def test_with_the_default_language_at_the_root_each_language_writes_its_own_headers(self):
        public = self.build(add_security_per_language, blog_languages="en-us, de-de", blog_hosting="netlify") / "public"
        headers = (public / "_headers").read_text()
        self.assertIn("default-src 'self'", headers)
        self.assertNotIn("X-Frame-Options: DENY", headers)
        self.assertTrue((public / "de" / "_headers").is_file(), public)
        self.assertIn("X-Frame-Options: DENY", (public / "de" / "_headers").read_text())


class LanguageSubdirectoryBuildTest(BuildTestCase, unittest.TestCase):
    """A stamp built with the default language in a subdirectory serves the files a host reads at the publish root (#19)."""

    def build_in_subdirectory(self, prepare=None, **answers):
        """Build a stamp of `answers` and two languages, each in a subdirectory; return its publish root.

        `prepare`, when given, is called with the stamp's directory before the build.
        """
        env = {"HUGO_DEFAULTCONTENTLANGUAGEINSUBDIR": "true"}
        public = self.build(prepare, env=env, blog_languages="en-us, de-de", **answers) / "public"
        self.assertTrue((public / "en" / "index.html").is_file())
        return public

    def test_the_headers_of_a_netlify_stamp_are_at_the_publish_root(self):
        public = self.build_in_subdirectory(add_security_per_language, blog_hosting="netlify")
        self.assertTrue((public / "_headers").is_file(), public)
        headers = (public / "_headers").read_text()
        self.assertIn("default-src 'self'", headers)
        self.assertEqual(headers, (public / "en" / "_headers").read_text())
        self.assertNotEqual(headers, (public / "de" / "_headers").read_text())

    def test_the_404_page_at_the_publish_root_is_the_default_languages_and_carries_the_map(self):
        for hosting in ["netlify", "static"]:
            with self.subTest(hosting=hosting):
                public = self.build_in_subdirectory(name=hosting, blog_hosting=hosting)
                self.assertTrue((public / "404.html").is_file(), public)
                page = (public / "404.html").read_text()
                self.assertEqual(page, (public / "en" / "404.html").read_text())
                self.assertNotEqual(page, (public / "de" / "404.html").read_text())
                carried = re.search(r"<script[^>]*\bid=[\"']?purl-map\b[^>]*>(.*?)</script>", page, re.S)
                self.assertIsNotNone(carried, page)
                purls = json.loads((public / "purls.json").read_text())
                self.assertNotEqual(purls["entries"], [])
                self.assertEqual(json.loads(carried.group(1)), purls)


if __name__ == "__main__":
    unittest.main()

"""The _redirects rule of an alias (#5), in a Hugo build of example content that carries relative aliases.

The reference build has no alias written by hand, so this builds a small site of its own:
the site config and the _redirects layout of template/, and one post with an alias of each kind.
With $STAMP naming a built stamp of the Netlify host, the config and the layout are the stamp's (#10).
It needs the pinned Hugo, from $HUGO or PATH, as record.py does.
"""

import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

import support
from build import HugoError, check_hugo, find_hugo, pinned_hugo_version
from stamp import built_stamp_under_test

TEMPLATE = support.ROOT / "template"

POST = textwrap.dedent(
    """\
    ---
    title: A post
    slug: a-post--72fzmb82r
    aliases: [./old-name, older-name/, ../elsewhere/oldest, /absolute-old/]
    params:
      purl:
        slug: a-post
        id: 72fzmb82r
    ---
    Body text.
    """
)

# The home page writes _redirects, the format template/'s config defines; the theme's formats and kinds stay out.
FIXTURE_CONFIG = textwrap.dedent(
    """\
    outputs:
      home: [HTML, redirects]
    disableKinds: [taxonomy, term, RSS, sitemap, robotsTXT, 404]
    """
)


def posts_route() -> str:
    """Return the route of the post, relative to the site's root: blog, where the stamp has the posts section,
    whose permalinks the route plan puts at /blog/ (#33); else posts, the folder of the post, as no permalink names it."""
    if (config_stamp() / "content" / "posts").is_dir():
        return "blog"
    return "posts"


def target() -> str:
    """Return the post's path, relative to the site's root."""
    return f"{posts_route()}/a-post--72fzmb82r/"


def alias_sources() -> list[str]:
    """Return the rules each alias gets, by the path the post's alias names, relative to the site's root."""
    return [f"{posts_route()}/old-name", f"{posts_route()}/older-name", "elsewhere/oldest", "absolute-old"]


def config_stamp() -> Path:
    """Return the stamp whose site config the small site builds with: the stamp under $STAMP, else the reference stamp."""
    return built_stamp_under_test() or support.reference_stamp()


def layouts_source() -> Path:
    """Return the layouts whose _redirects layout the small site copies: the stamp's under $STAMP, else template/'s."""
    stamp = built_stamp_under_test()
    if stamp is None:
        return TEMPLATE / "layouts"
    return stamp / "layouts"


def write_site(site: Path) -> None:
    """Write the small site to `site`: the post, the fixture config, and the _redirects layout of layouts_source with its partials."""
    (site / "content" / "posts" / "a").mkdir(parents=True)
    (site / "content" / "posts" / "a" / "index.md").write_text(POST)
    (site / "fixture.yaml").write_text(FIXTURE_CONFIG)
    layouts = site / "layouts"
    (layouts / "_partials").mkdir(parents=True)
    shutil.copy2(layouts_source() / "index.redirects", layouts / "index.redirects")
    shutil.copytree(layouts_source() / "_partials" / "purl", layouts / "_partials" / "purl")
    (layouts / "single.html").write_text("{{ .Title }}")
    (layouts / "list.html").write_text("{{ .Title }}")


def build(site: Path, base_url: str, env: dict[str, str]) -> Path:
    """Build `site` with the config of config_stamp under `base_url`; return the publish directory.

    Errors:
        HugoError with Hugo's output when the build exits non-zero.
    """
    hugo = find_hugo(None)
    check_hugo(hugo, pinned_hugo_version(TEMPLATE))
    public = site / f"public-{len(list(site.glob('public-*')))}"
    config = f"{config_stamp() / 'config' / '_default' / 'hugo.yaml'},{site / 'fixture.yaml'}"
    command = [hugo, "--source", str(site), "--config", config, "--baseURL", base_url, "--destination", str(public)]
    result = subprocess.run(command, capture_output=True, text=True, env={**os.environ, **env}, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise HugoError(f"Hugo build failed: command={command} exit={result.returncode}\n{result.stdout}{result.stderr}")
    return public


def alias_rules(public: Path) -> list[list[str]]:
    lines = [line.strip() for line in (public / "_redirects").read_text().splitlines()]
    return [line.split() for line in lines if line and not line.startswith("#") and line.endswith(" 301")]


class RelativeAliasTest(unittest.TestCase):
    def setUp(self):
        self.site = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.site)
        write_site(self.site)

    def check(self, public: Path, prefix: str) -> None:
        rules = alias_rules(public)
        self.assertCountEqual(rules, [[f"{prefix}{source}", f"{prefix}{target()}", "301"] for source in alias_sources()])

    def test_a_relative_alias_resolves_against_the_parent_path_of_its_page(self):
        self.check(build(self.site, "https://example.org/", {}), "/")

    def test_a_relative_alias_resolves_under_a_base_path_with_the_language_in_a_subdirectory(self):
        public = build(self.site, "https://example.org/blog/", {"HUGO_DEFAULTCONTENTLANGUAGEINSUBDIR": "true"})
        self.check(public, "/blog/en/")

    def test_each_alias_rule_names_the_path_of_the_alias_page_hugo_writes(self):
        public = build(self.site, "https://example.org/blog/", {"HUGO_DEFAULTCONTENTLANGUAGEINSUBDIR": "true"})
        for source, target, _ in alias_rules(public):
            page = public / source.removeprefix("/blog/") / "index.html"
            self.assertIn(f"https://example.org{target}", page.read_text(), source)


if __name__ == "__main__":
    unittest.main()

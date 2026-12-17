"""template/ builds on Hugo Blox modules/blox v0.12.0, with its custom layer on top (#3)."""

import re
import tomllib
import unittest

import support

TEMPLATE = support.ROOT / "template"
LAYOUTS = TEMPLATE / "layouts"


def config(name: str) -> str:
    """Return the config file `name` of the stamp the reference is built from (#7)."""
    return (support.reference_stamp() / "config" / "_default" / name).read_text()

BLOX = "github.com/HugoBlox/kit/modules/blox"
NETLIFY = "github.com/HugoBlox/kit/modules/integrations/netlify"

# The Hugo versions modules/blox v0.12.0 declares: 0.158 to 0.159.
DECLARED_HUGO = {(0, 158), (0, 159)}

SHORTCODES = [
    "article.html",
    "bibliography.html",
    "citation.html",
    "protected-address.html",
    "protected-email.html",
    "protected-phone.html",
    "series-nav.html",
    "wiki.html",
]


def yaml_value(text: str, dotted: str) -> str | None:
    """Return the scalar at `dotted` in a block-style YAML mapping, unquoted.

    Reads only nested `key: value` mappings, enough for the site's config files.
    Returns None when a key on the path is missing.
    """
    keys = dotted.split(".")
    depth = 0
    indent = -1
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        current = len(line) - len(line.lstrip())
        if depth and current <= indent:
            return None
        match = re.match(r"\s*([\w-]+):(.*)$", line)
        if not match or match.group(1) != keys[depth] or (depth and current <= indent):
            continue
        indent = current
        depth += 1
        if depth == len(keys):
            # A comment starts at a `#` after whitespace; a `#` inside a value, as in "#ff8000", stays.
            value = re.sub(r"\s+#.*$", "", match.group(2)).strip()
            return value.strip("'\"")
    return None


def top_level_keys(text: str) -> list[str]:
    return re.findall(r"^([\w-]+):", text, re.M)


def required_modules() -> dict[str, str]:
    """Return the modules the go.mod of the reference stamp requires, with their versions (#7)."""
    go_mod = (support.reference_stamp() / "go.mod").read_text()
    return dict(re.findall(r"^\s*(github\.com/\S+)\s+(\S+)", go_mod, re.M))


class YamlValueTest(unittest.TestCase):
    TEXT = "a:\n  b:\n    c: 'x'  # note\n  d: y\ne: z\nf: \"#ff8000\"  # colour\n"

    def test_returns_nested_scalar(self):
        self.assertEqual(yaml_value(self.TEXT, "a.b.c"), "x")
        self.assertEqual(yaml_value(self.TEXT, "a.d"), "y")
        self.assertEqual(yaml_value(self.TEXT, "e"), "z")

    def test_keeps_a_hash_inside_a_value(self):
        self.assertEqual(yaml_value(self.TEXT, "f"), "#ff8000")

    def test_returns_none_for_a_missing_key(self):
        self.assertIsNone(yaml_value(self.TEXT, "a.b.x"))
        self.assertIsNone(yaml_value(self.TEXT, "a.e"))


class PinnedVersionsTest(unittest.TestCase):
    def test_requires_the_tagged_blox_release(self):
        self.assertEqual(required_modules().get(BLOX), "v0.12.0")

    def test_requires_the_tagged_netlify_integration(self):
        self.assertRegex(required_modules().get(NETLIFY, ""), r"^v\d+\.\d+\.\d+$")

    def test_requires_no_module_of_the_old_repository(self):
        old = [path for path in required_modules() if "hugo-blox-builder" in path]
        self.assertEqual(old, [])

    def test_imports_the_new_modules(self):
        imports = re.findall(r"^\s*- path: (\S+)", config("module.yaml"), re.M)
        self.assertEqual(sorted(imports), sorted([BLOX, NETLIFY]))

    def test_pins_a_hugo_version_blox_declares(self):
        netlify = tomllib.loads((TEMPLATE / "netlify.toml").read_text())
        version = netlify["build"]["environment"]["HUGO_VERSION"]
        major, minor, _ = (int(part) for part in version.split("."))
        self.assertIn((major, minor), DECLARED_HUGO, version)

    def test_hugoblox_yaml_names_the_same_hugo_version(self):
        netlify = tomllib.loads((TEMPLATE / "netlify.toml").read_text())
        version = netlify["build"]["environment"]["HUGO_VERSION"]
        hugoblox = (TEMPLATE / "hugoblox.yaml").read_text()
        self.assertEqual(yaml_value(hugoblox, "build.hugo_version"), version)


class HugoConfigTest(unittest.TestCase):
    def setUp(self):
        self.hugo = config("hugo.yaml")

    def test_the_permalinks_follow_the_route_plan(self):
        # The route plan of #33.
        expected = {
            "authors": "/authors/:slug/",
            "tags": "/tags/:slug/",
            "page.posts": "/blog/:slug/",
            "section.posts": "/blog/",
            "taxonomy.series": "/blog/series/",
            "term.series": "/blog/series/:slugorcontentbasename/",
            "taxonomy.articles": "/kb/articles/",
            "term.articles": "/kb/articles/:slugorcontentbasename/",
            "projects": "/projects/:slug/",
            "publications": "/publications/:slug/",
        }
        for key, pattern in expected.items():
            self.assertEqual(yaml_value(self.hugo, f"permalinks.{key}"), pattern, key)

    def test_keeps_the_series_and_articles_taxonomies(self):
        self.assertEqual(yaml_value(self.hugo, "taxonomies.series"), "series")
        self.assertEqual(yaml_value(self.hugo, "taxonomies.article"), "articles")

    def test_home_outputs_purlmap(self):
        outputs = yaml_value(self.hugo, "outputs.home")
        self.assertIn("purlmap", outputs)

    def test_home_outputs_llms_txt(self):
        # The output stays empty, and Hugo writes no file, while the docs switch is off (#8).
        outputs = yaml_value(self.hugo, "outputs.home")
        self.assertIn("LLM", outputs)
        self.assertTrue((LAYOUTS / "home.llm.txt").is_file())

    def test_defines_the_purlmap_output_format(self):
        self.assertEqual(yaml_value(self.hugo, "outputFormats.purlmap.baseName"), "purls")
        self.assertEqual(yaml_value(self.hugo, "outputFormats.purlmap.mediaType"), "application/json")

    def test_writes_the_map_and_the_netlify_rules_at_the_publish_root(self):
        # With the language in a subdirectory, Hugo writes a home output under /en/, where Netlify reads no _redirects (#5).
        self.assertEqual(yaml_value(self.hugo, "outputFormats.purlmap.root"), "true")
        self.assertEqual(yaml_value(self.hugo, "outputFormats.redirects.root"), "true")

    def test_cascade_uses_target(self):
        self.assertNotIn("_target:", self.hugo)


class ParametersTest(unittest.TestCase):
    def setUp(self):
        self.params = config("params.yaml")

    def test_theme_parameters_live_under_hugoblox(self):
        self.assertEqual(top_level_keys(self.params), ["hugoblox", "docs"])
        self.assertEqual(yaml_value(self.params, "hugoblox.schema"), "2.0")

    def test_ports_the_site_identity(self):
        self.assertEqual(yaml_value(self.params, "hugoblox.identity.type"), "person")
        self.assertEqual(yaml_value(self.params, "hugoblox.identity.description"), "An example blog.")

    def test_keeps_the_organization_name_empty(self):
        # The old marketing.seo.org_name was ''. An empty organization makes
        # modules/blox fall back to hugoblox.identity.name for the publisher.
        self.assertEqual(yaml_value(self.params, "hugoblox.identity.organization"), "")

    def test_ports_the_theme_colours(self):
        self.assertEqual(yaml_value(self.params, "hugoblox.theme.mode"), "dark")
        # primary-500 of the old theme, assets/css/themes/site_theme.css: 255 128 0
        self.assertEqual(yaml_value(self.params, "hugoblox.theme.colors.primary"), "#ff8000")

    def test_keeps_comments_off(self):
        self.assertEqual(yaml_value(self.params, "hugoblox.comments.enable"), "false")
        self.assertEqual(yaml_value(self.params, "hugoblox.comments.provider"), "")

    def test_ports_the_locale(self):
        self.assertEqual(yaml_value(self.params, "hugoblox.locale.date_format"), "Jan 2, 2006")
        self.assertEqual(yaml_value(self.params, "hugoblox.locale.time_format"), "15:04")

    def test_the_docs_switch_is_off(self):
        # With it off the site builds as before the docs section existed (#8).
        self.assertEqual(yaml_value(self.params, "docs.enable"), "false")

    def test_no_old_theme_stylesheet(self):
        self.assertFalse((TEMPLATE / "assets" / "css" / "themes").exists())


class MenusTest(unittest.TestCase):
    def test_keeps_the_main_menu(self):
        menus = config("menus.yaml")
        # A section's entry names its page, whose route the permalinks set (#33).
        entries = re.findall(r"- name: (.+)\n\s+(?:url|pageRef): (.+)\n\s+weight: (\d+)", menus)
        self.assertEqual(
            entries,
            [("Home", "/", "10"), ("Blog", "/posts", "20"), ("Series", "/series", "25"), ("Projects", "/projects", "30")],
        )


class DocsSectionTest(unittest.TestCase):
    DOCS = TEMPLATE / "content" / "docs"

    def markdown(self):
        return sorted(self.DOCS.rglob("*.md"))

    def test_a_content_adapter_holds_the_switch(self):
        adapter = (self.DOCS / "_content.gotmpl").read_text()
        self.assertIn("site.Params.docs.enable", adapter)

    def test_the_example_docs_nest_two_levels(self):
        depths = {len(path.relative_to(self.DOCS).parts) for path in self.markdown()}
        self.assertEqual(max(depths), 3)

    def test_every_nested_folder_is_a_section(self):
        folders = {path.parent for path in self.markdown()} - {self.DOCS}
        self.assertEqual([folder for folder in folders if not (folder / "_index.md").is_file()], [])

    def test_every_example_page_has_a_title_and_a_description_in_its_front_matter(self):
        for path in self.markdown():
            front_matter = path.read_text().split("---\n")[1]
            self.assertIsNotNone(yaml_value(front_matter, "title"), path)
            self.assertIsNotNone(yaml_value(front_matter, "description"), path)

    def test_every_example_page_links_to_another_with_a_relative_markdown_link(self):
        relative = re.compile(r"\]\((?![a-z]+:|/|#)([^)\s]*)")
        for path in self.markdown():
            self.assertNotEqual(relative.findall(path.read_text()), [], path)


class AuthorsTest(unittest.TestCase):
    def test_author_lives_in_data_authors(self):
        author = (support.reference_stamp() / "data" / "authors" / "pando.yaml").read_text()
        self.assertEqual(yaml_value(author, "schema"), "hugoblox/author/v1")
        self.assertEqual(yaml_value(author, "name.display"), "Pando")

    def test_no_author_page_under_content(self):
        self.assertFalse((support.reference_stamp() / "content" / "authors" / "pando").exists())


class CustomLayerTest(unittest.TestCase):
    def test_shortcodes_live_in_underscore_shortcodes(self):
        found = sorted(path.name for path in (LAYOUTS / "_shortcodes").iterdir())
        self.assertEqual(found, SHORTCODES)

    def test_hooks_live_in_underscore_partials(self):
        self.assertTrue((LAYOUTS / "_partials" / "hooks" / "head-end" / "seo.html").is_file())
        self.assertTrue((LAYOUTS / "_partials" / "hooks" / "body-end" / "custom.html").is_file())

    def test_comments_partial_lives_in_underscore_partials(self):
        self.assertTrue((LAYOUTS / "_partials" / "comments" / "giscus.html").is_file())

    def test_comments_partial_reads_the_hugoblox_parameters(self):
        giscus = (LAYOUTS / "_partials" / "comments" / "giscus.html").read_text()
        self.assertIn("site.Params.hugoblox.comments.giscus", giscus)
        self.assertNotIn("site.Params.features", giscus)

    def test_comments_partial_follows_the_theme_toggle_of_the_site(self):
        # Why the override stays (#6): the giscus partial of modules/blox v0.12.0 sets one theme,
        # `theme` or preferred_color_scheme, which follows the reader's system and not the site's toggle.
        giscus = (LAYOUTS / "_partials" / "comments" / "giscus.html").read_text()
        self.assertIn("document.addEventListener('hbThemeChange'", giscus)
        self.assertIn("$config.theme_light", giscus)
        self.assertIn("$config.theme_dark", giscus)

    def test_no_old_layout_directories(self):
        for old in ("partials", "shortcodes"):
            self.assertFalse((LAYOUTS / old).exists(), old)

    def test_no_second_comments_partial(self):
        # The old theme looked the provider up as partials/comments/<provider>.html;
        # modules/blox looks it up as comments/<provider>.html.
        self.assertEqual(list(LAYOUTS.rglob("partials/partials")), [])
        self.assertEqual(list(LAYOUTS.rglob("_partials/partials")), [])

    def test_purlmap_template_mounts_as_home_purlmap_json(self):
        module = config("module.yaml")
        self.assertIn("  - source: mounts/home.purlmap.json.tmpl\n    target: layouts/home.purlmap.json\n", module)
        self.assertTrue((TEMPLATE / "mounts" / "home.purlmap.json.tmpl").is_file())


SEO = LAYOUTS / "_partials" / "hooks" / "head-end" / "seo.html"


def declared_variables(text: str) -> list[str]:
    """Return each `$name` a Go template declares with `:=`, once per declaration, in order."""
    return re.findall(r"(\$\w+)\s*:=", text)


def unread_variables(text: str) -> list[str]:
    """Return the declared variables no template action reads, sorted.

    An action that assigns a variable does not count as reading it,
    so `{{ $a = merge $a $b }}` reads $b and not $a.
    """
    actions = re.findall(r"\{\{(.*?)\}\}", text, re.S)
    unread = []
    for name in sorted(set(declared_variables(text))):
        assigns = re.compile(re.escape(name) + r"\s*:?=")
        mentions = re.compile(re.escape(name) + r"\b")
        if not any(mentions.search(action) and not assigns.search(action) for action in actions):
            unread.append(name)
    return unread


class DeclaredVariablesTest(unittest.TestCase):
    def test_lists_each_declaration(self):
        text = "{{ $a := 1 }}{{ $b := 2 }}{{- $a := 3 -}}{{ $a = 4 }}{{ $c }}"
        self.assertEqual(declared_variables(text), ["$a", "$b", "$a"])

    def test_returns_nothing_for_a_template_without_declarations(self):
        self.assertEqual(declared_variables("{{ .Title }}"), [])


class UnreadVariablesTest(unittest.TestCase):
    def test_returns_a_variable_only_assigned(self):
        text = "{{ $a := dict }}{{ $b := 1 }}{{ $a = merge $a (dict \"b\" $b) }}"
        self.assertEqual(unread_variables(text), ["$a"])

    def test_counts_a_read_in_another_action(self):
        text = "{{ $a := 1 }}{{ with $a }}{{ . }}{{ end }}"
        self.assertEqual(unread_variables(text), [])

    def test_does_not_mistake_a_longer_name_for_a_read(self):
        text = "{{ $a := 1 }}{{ $ab := 2 }}{{ $ab }}"
        self.assertEqual(unread_variables(text), ["$a"])

    def test_returns_nothing_for_a_template_without_declarations(self):
        self.assertEqual(unread_variables("{{ .Title }}"), [])


class SeoPartialTest(unittest.TestCase):
    """seo.html adds to the JSON-LD of modules/blox only what it lacks (#6)."""

    def setUp(self):
        self.seo = SEO.read_text()

    def test_emits_one_jsonld_block(self):
        self.assertEqual(self.seo.count("application/ld+json"), 1)

    def test_reads_the_persistent_id_and_the_entities(self):
        self.assertIn(".Params.purl.id", self.seo)
        self.assertIn(".Params.entities", self.seo)

    def test_reads_no_author(self):
        # Hugo removed .Site.Author; the old author pages lived under content/authors/.
        for removed in ("Site.Author", "Params.author", "authors"):
            self.assertNotIn(removed, self.seo)

    def test_decides_nothing_on_the_page_type(self):
        self.assertNotIn(".Type", self.seo)

    def test_declares_each_variable_once(self):
        names = declared_variables(self.seo)
        twice = sorted({name for name in names if names.count(name) > 1})
        self.assertEqual(twice, [])

    def test_reads_each_variable_it_declares(self):
        self.assertEqual(unread_variables(self.seo), [])

    def test_writes_no_robots_tag(self):
        # modules/blox v0.12.0 writes noindex for a page with private: true (site_head.html),
        # and a page without a robots tag is indexed and followed.
        for robots in ('name="robots"', "seo.private", "generated_meta"):
            self.assertNotIn(robots, self.seo)

    def test_writes_no_keywords_tag(self):
        self.assertNotIn('name="keywords"', self.seo)
        self.assertNotIn(".Params.keywords", self.seo)


class FontsTest(unittest.TestCase):
    def setUp(self):
        self.doc = (support.ROOT / "docs" / "fonts.md").read_text()

    def test_records_how_blox_loads_fonts(self):
        for path in ("system-sans", "assets/dist/font/", "fonts.googleapis.com"):
            self.assertIn(path, self.doc)

    def test_records_whether_the_default_requests_a_third_party_host(self):
        self.assertIn("The default font pack makes no request to a third-party host.", self.doc)

    def test_names_the_ticket_that_makes_the_font_a_choice(self):
        self.assertIn("pandoscope/blog-scaffold#7", self.doc)


if __name__ == "__main__":
    unittest.main()

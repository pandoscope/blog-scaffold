"""template/ builds on Hugo Blox modules/blox v0.12.0, with its custom layer on top (#3)."""

import re
import tomllib
import unittest

import support

TEMPLATE = support.ROOT / "template"
CONFIG = TEMPLATE / "config" / "_default"
LAYOUTS = TEMPLATE / "layouts"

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
    go_mod = (TEMPLATE / "go.mod").read_text()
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
        imports = re.findall(r"^\s*- path: (\S+)", (CONFIG / "module.yaml").read_text(), re.M)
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
        self.hugo = (CONFIG / "hugo.yaml").read_text()

    def test_keeps_the_permalinks(self):
        expected = {
            "authors": "/authors/:slug/",
            "tags": "/tags/:slug/",
            "categories": "/categories/:slug/",
            "posts": "/posts/:slug/",
            "projects": "/projects/:slug/",
            "publications": "/publications/:slug/",
        }
        for section, pattern in expected.items():
            self.assertEqual(yaml_value(self.hugo, f"permalinks.{section}"), pattern, section)

    def test_keeps_the_series_and_articles_taxonomies(self):
        self.assertEqual(yaml_value(self.hugo, "taxonomies.series"), "series")
        self.assertEqual(yaml_value(self.hugo, "taxonomies.article"), "articles")

    def test_home_outputs_purlmap(self):
        outputs = yaml_value(self.hugo, "outputs.home")
        self.assertIn("purlmap", outputs)

    def test_defines_the_purlmap_output_format(self):
        self.assertEqual(yaml_value(self.hugo, "outputFormats.purlmap.baseName"), "purls")
        self.assertEqual(yaml_value(self.hugo, "outputFormats.purlmap.mediaType"), "application/json")

    def test_cascade_uses_target(self):
        self.assertNotIn("_target:", self.hugo)


class ParametersTest(unittest.TestCase):
    def setUp(self):
        self.params = (CONFIG / "params.yaml").read_text()

    def test_theme_parameters_live_under_hugoblox(self):
        self.assertEqual(top_level_keys(self.params), ["hugoblox", "seo"])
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

    def test_keeps_the_seo_parameters_of_the_custom_layer(self):
        self.assertEqual(yaml_value(self.params, "seo.publisherType"), "Person")

    def test_no_old_theme_stylesheet(self):
        self.assertFalse((TEMPLATE / "assets" / "css" / "themes").exists())


class MenusTest(unittest.TestCase):
    def test_keeps_the_main_menu(self):
        menus = (CONFIG / "menus.yaml").read_text()
        entries = re.findall(r"- name: (.+)\n\s+url: (.+)\n\s+weight: (\d+)", menus)
        self.assertEqual(
            entries,
            [("Home", "/", "10"), ("Blog", "posts/", "20"), ("Series", "series/", "25"), ("Projects", "projects/", "30")],
        )


class AuthorsTest(unittest.TestCase):
    def test_author_lives_in_data_authors(self):
        author = (TEMPLATE / "data" / "authors" / "admin.yaml").read_text()
        self.assertEqual(yaml_value(author, "schema"), "hugoblox/author/v1")
        self.assertEqual(yaml_value(author, "name.display"), "Jane Example")

    def test_no_author_page_under_content(self):
        self.assertFalse((TEMPLATE / "content" / "authors" / "admin").exists())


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

    def test_no_old_layout_directories(self):
        for old in ("partials", "shortcodes"):
            self.assertFalse((LAYOUTS / old).exists(), old)

    def test_no_second_comments_partial(self):
        # The old theme looked the provider up as partials/comments/<provider>.html;
        # modules/blox looks it up as comments/<provider>.html.
        self.assertEqual(list(LAYOUTS.rglob("partials/partials")), [])
        self.assertEqual(list(LAYOUTS.rglob("_partials/partials")), [])

    def test_purlmap_template_mounts_as_home_purlmap_json(self):
        module = (CONFIG / "module.yaml").read_text()
        self.assertIn("  - source: mounts/home.purlmap.json.tmpl\n    target: layouts/home.purlmap.json\n", module)
        self.assertTrue((TEMPLATE / "mounts" / "home.purlmap.json.tmpl").is_file())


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

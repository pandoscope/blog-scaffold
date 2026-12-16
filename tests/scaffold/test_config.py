"""Each answer reaches the site's config (#7)."""

import json
import unittest

import support
from support import yaml_scalar


class ConfigTestCase(support.StampTestCase):
    def config(self, name: str, **answers) -> str:
        """Return config/_default/`name` of a stamp rendered with `answers`."""
        return (self.stamp(**answers) / "config" / "_default" / name).read_text()


class SiteTest(ConfigTestCase, unittest.TestCase):
    def test_title_and_base_url_reach_hugo(self):
        hugo = self.config("hugo.yaml", blog_title="Notes", blog_base_url="https://notes.example.net/")
        self.assertEqual(yaml_scalar(hugo, "title"), "Notes")
        self.assertEqual(yaml_scalar(hugo, "baseURL"), "https://notes.example.net/")

    def test_a_title_with_quotes_and_a_colon_stays_one_value(self):
        title = 'Notes: "on" things'
        self.assertEqual(yaml_scalar(self.config("hugo.yaml", blog_title=title), "title"), title)
        self.assertEqual(yaml_scalar(self.config("params.yaml", blog_title=title), "hugoblox.identity.name"), title)

    def test_description_reaches_the_identity(self):
        params = self.config("params.yaml", blog_description="Short notes.")
        self.assertEqual(yaml_scalar(params, "hugoblox.identity.description"), "Short notes.")


class IdentityTest(ConfigTestCase, unittest.TestCase):
    def test_a_person_owns_the_copyright(self):
        params = self.config("params.yaml", blog_author="Pando")
        self.assertEqual(yaml_scalar(params, "hugoblox.identity.type"), "person")
        self.assertEqual(yaml_scalar(params, "hugoblox.identity.organization"), "")
        self.assertIn("© {year} Pando.", params)

    def test_an_organisation_is_the_identity_and_owns_the_copyright(self):
        params = self.config("params.yaml", blog_author="Pando Collective", blog_identity_type="organization")
        self.assertEqual(yaml_scalar(params, "hugoblox.identity.type"), "organization")
        self.assertEqual(yaml_scalar(params, "hugoblox.identity.organization"), "Pando Collective")
        self.assertIn("© {year} Pando Collective.", params)


class RepositoryTest(ConfigTestCase, unittest.TestCase):
    def test_a_repository_is_linked(self):
        params = self.config("params.yaml", blog_repository="https://github.com/example/notes/")
        self.assertEqual(yaml_scalar(params, "hugoblox.repository.enable"), "true")
        self.assertEqual(yaml_scalar(params, "hugoblox.repository.url"), "https://github.com/example/notes/")

    def test_no_repository_links_none(self):
        params = self.config("params.yaml", blog_repository="")
        self.assertEqual(yaml_scalar(params, "hugoblox.repository.enable"), "false")


class AppearanceTest(ConfigTestCase, unittest.TestCase):
    def test_theme_colour_and_mode_reach_the_theme(self):
        params = self.config("params.yaml", blog_theme_color="#0a7ea4", blog_theme_mode="light")
        self.assertEqual(yaml_scalar(params, "hugoblox.theme.colors.primary"), "#0a7ea4")
        self.assertEqual(yaml_scalar(params, "hugoblox.theme.mode"), "light")

    def test_the_font_names_a_font_pack(self):
        params = self.config("params.yaml", blog_font="system")
        self.assertEqual(yaml_scalar(params, "hugoblox.typography.pack"), "system")

    def test_the_default_font_is_the_bundled_modern_pack(self):
        self.assertEqual(yaml_scalar(self.config("params.yaml"), "hugoblox.typography.pack"), "modern")


class CommentsTest(ConfigTestCase, unittest.TestCase):
    GISCUS = {
        "blog_giscus_repo": "example/notes",
        "blog_giscus_repo_id": "R_1",
        "blog_giscus_category": "Comments",
        "blog_giscus_category_id": "DIC_1",
    }

    def test_giscus_with_its_values(self):
        params = self.config("params.yaml", blog_comments="giscus", **self.GISCUS)
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.enable"), "true")
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.provider"), "giscus")
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.giscus.repo"), "example/notes")
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.giscus.repo_id"), "R_1")
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.giscus.category"), "Comments")
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.giscus.category_id"), "DIC_1")

    def test_giscus_speaks_the_default_language(self):
        params = self.config("params.yaml", blog_comments="giscus", blog_languages="de-de, en-us", **self.GISCUS)
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.giscus.language_code"), "de")

    def test_no_comments_by_default(self):
        params = self.config("params.yaml")
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.enable"), "false")
        self.assertEqual(yaml_scalar(params, "hugoblox.comments.provider"), "")


class AnalyticsTest(ConfigTestCase, unittest.TestCase):
    def test_the_id_reaches_the_chosen_provider_only(self):
        params = self.config("params.yaml", blog_analytics="plausible", blog_analytics_id="notes.example.net")
        self.assertEqual(yaml_scalar(params, "hugoblox.analytics.plausible.domain"), "notes.example.net")
        self.assertEqual(yaml_scalar(params, "hugoblox.analytics.google.measurement_id"), "")
        self.assertEqual(yaml_scalar(params, "hugoblox.analytics.fathom.site_id"), "")

    def test_no_analytics_by_default(self):
        params = self.config("params.yaml")
        for key in ["google.measurement_id", "plausible.domain", "fathom.site_id", "pirsch.site_id", "baidu.site_id"]:
            self.assertEqual(yaml_scalar(params, f"hugoblox.analytics.{key}"), "", key)


class LanguagesTest(ConfigTestCase, unittest.TestCase):
    def test_each_language_gets_its_key_and_code(self):
        languages = self.config("languages.yaml", blog_languages="de-de, en-us")
        self.assertEqual(support.top_level_keys(languages), ["de", "en"])
        self.assertEqual(yaml_scalar(languages, "de.languageCode"), "de-de")
        self.assertEqual(yaml_scalar(languages, "en.languageCode"), "en-us")

    def test_the_first_language_is_the_default(self):
        hugo = self.config("hugo.yaml", blog_languages="de-de, en-us")
        self.assertEqual(yaml_scalar(hugo, "defaultContentLanguage"), "de")

    def test_english_by_default(self):
        self.assertEqual(yaml_scalar(self.config("languages.yaml"), "en.languageCode"), "en-us")


class LicenceTest(ConfigTestCase, unittest.TestCase):
    def licence(self, choice: str) -> tuple[str, str, str]:
        params = self.config("params.yaml", blog_content_licence=choice)
        return tuple(
            yaml_scalar(params, f"hugoblox.copyright.license.{key}")
            for key in ["allow_commercial", "allow_derivatives", "share_alike"]
        )

    def test_cc_by_sa(self):
        self.assertEqual(self.licence("cc-by-sa"), ("true", "true", "true"))

    def test_cc_by(self):
        self.assertEqual(self.licence("cc-by"), ("true", "true", "false"))

    def test_cc_by_nc_nd(self):
        self.assertEqual(self.licence("cc-by-nc-nd"), ("false", "false", "false"))


class DocsTest(ConfigTestCase, unittest.TestCase):
    def test_the_docs_answer_sets_the_docs_switch(self):
        self.assertEqual(yaml_scalar(self.config("params.yaml", blog_docs=True), "docs.enable"), "true")

    def test_docs_are_off_by_default(self):
        self.assertEqual(yaml_scalar(self.config("params.yaml"), "docs.enable"), "false")

    def test_the_docs_sources_answer_fills_docs_sources(self):
        sources = [
            {"name": "tool", "title": "Tool", "repo_url": "https://github.com/acme/tool", "branch": "main", "dir": "docs"},
            {"name": "wiki", "title": "Wiki: \"notes\"", "weight": 20, "repo_url": "https://forge.example/acme/wiki", "branch": "trunk", "dir": "."},
        ]
        params = self.config("params.yaml", blog_docs=True, blog_docs_sources=sources)
        self.assertEqual(json.loads(yaml_scalar(params, "docs.sources")), sources)

    def test_the_docs_section_names_no_source_by_default(self):
        self.assertEqual(yaml_scalar(self.config("params.yaml", blog_docs=True), "docs.sources"), "[]")


if __name__ == "__main__":
    unittest.main()

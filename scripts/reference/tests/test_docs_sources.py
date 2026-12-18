"""The content adapter builds the docs section from the docs folders of other repositories (#9)."""

import json
import re
import subprocess
import tomllib
import unittest

import support
from hugo_fixture import DOCS_SOURCES_MOUNT, ICO_MEDIA_TYPE, TEMPLATE, build_sources_fixture, docs_page

DEMO = {
    "name": "demo",
    "title": "Demo",
    "weight": 7,
    "repo_url": "https://forge.example/acme/demo",
    "branch": "main",
    "dir": "docs",
}

INSTALL = """\
Some intro.

```sh
# not a title
```

# Install the tool

Text.

![A plot](../img/shared.png)
"""

FRONT = """\
---
title: From front matter
description: A page with front matter.
weight: 2
date: 2026-01-02
audience: humans
---
# Other heading

Body of the page.
"""

TOML = """\
+++
title = 'Term A'
+++
A term.
"""

TREE = {
    "demo/docs/README.md": "# Demo docs\n\nIntro of the demo.\n",
    "demo/docs/guide/README.md": "# The guide\n\nGuide text.\n",
    "demo/docs/guide/install.md": INSTALL,
    "demo/docs/guide/front.md": FRONT,
    "demo/docs/guide/getting-started.md": "No heading here.\n",
    "demo/docs/guide/img/plot.png": "png",
    "demo/docs/img/shared.png": "png",
    "demo/docs/guide/img/banner.avif": "image",
    "demo/docs/guide/img/diagram.bmp": "image",
    "demo/docs/guide/img/scan.tiff": "image",
    "demo/docs/guide/img/scan.tif": "image",
    "demo/docs/guide/img/favicon.ico": "image",
    "demo/docs/guide/img/photo.heic": "image",
    "demo/docs/guide/img/photo.heif": "image",
    "demo/docs/guide/.hidden.png": "png",
    "demo/docs/guide/notes.txt": "notes",
    "demo/docs/conf.py": "project = 'demo'\n",
    "demo/docs/decisions/0001-use-hugo.md": "# 1. Use Hugo\n\nWe use Hugo.\n",
    "demo/docs/glossary/term-a.md": TOML,
    "demo/docs/glossary/marked-up.md": "## The `term` and [a link](term-a.md)\n\nText.\n",
    "demo/README.md": "# The repository, outside the docs folder\n",
}


class SourcePagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        other = {**DEMO, "name": "other", "title": "Other", "weight": 8}
        trees = {**TREE, "other/docs/start.md": "# Start\n\nOther start.\n"}
        result, out = build_sources_fixture([DEMO, other], trees)
        if result.returncode != 0:
            raise AssertionError(f"The fixture failed to build:\n{result.stdout}{result.stderr}")
        cls.out = out

    def page(self, url):
        return docs_page(self.out, url)

    def test_a_readme_at_the_root_is_the_section_page_of_the_source(self):
        page = self.page("/docs/demo/")
        self.assertEqual(page["kind"], "section")
        self.assertEqual(page["title"], "Demo docs")
        self.assertIn("Intro of the demo.", page["content"])

    def test_the_section_of_the_source_carries_its_title_and_weight_in_the_sidebar(self):
        page = self.page("/docs/demo/")
        self.assertEqual(page["linkTitle"], "Demo")
        self.assertEqual(page["weight"], 7)

    def test_a_readme_in_a_folder_is_the_section_page_of_the_folder(self):
        page = self.page("/docs/demo/guide/")
        self.assertEqual(page["kind"], "section")
        self.assertEqual(page["title"], "The guide")
        self.assertIn("/docs/demo/guide/install/", page["pages"])

    def test_a_folder_without_readme_is_a_section_titled_after_the_folder(self):
        page = self.page("/docs/demo/decisions/")
        self.assertEqual(page["kind"], "section")
        self.assertEqual(page["title"], "Decisions")
        self.assertIn("/docs/demo/decisions/0001-use-hugo/", page["pages"])

    def test_the_folders_nest_below_the_section_of_the_source(self):
        pages = self.page("/docs/demo/")["pages"]
        for url in ("/docs/demo/guide/", "/docs/demo/decisions/"):
            self.assertIn(url, pages)

    def test_a_file_without_front_matter_takes_its_first_heading_as_title(self):
        self.assertEqual(self.page("/docs/demo/decisions/0001-use-hugo/")["title"], "1. Use Hugo")

    def test_a_heading_that_opens_the_file_leaves_the_body(self):
        content = self.page("/docs/demo/decisions/0001-use-hugo/")["content"]
        self.assertNotIn("<h1", content)
        self.assertIn("We use Hugo.", content)

    def test_a_hash_line_in_a_code_fence_is_no_heading(self):
        page = self.page("/docs/demo/guide/install/")
        self.assertEqual(page["title"], "Install the tool")
        self.assertIn("# not a title", page["content"])

    def test_a_title_drops_the_markup_of_its_heading(self):
        self.assertEqual(self.page("/docs/glossary/marked-up/")["title"], "The term and a link")

    def test_a_file_without_heading_is_titled_after_its_file_name(self):
        self.assertEqual(self.page("/docs/demo/guide/getting-started/")["title"], "Getting started")

    def test_a_file_with_front_matter_takes_its_title_and_fields(self):
        page = self.page("/docs/demo/guide/front/")
        self.assertEqual(page["title"], "From front matter")
        self.assertEqual(page["description"], "A page with front matter.")
        self.assertEqual(page["weight"], 2)
        self.assertEqual(page["date"], "2026-01-02")
        self.assertEqual(page["params"]["audience"], "humans")

    def test_front_matter_leaves_the_body(self):
        content = self.page("/docs/demo/guide/front/")["content"]
        self.assertNotIn("title:", content)
        self.assertIn("Other heading", content)

    def test_a_file_with_toml_front_matter_takes_its_title(self):
        page = self.page("/docs/glossary/term-a/")
        self.assertEqual(page["title"], "Term A")
        self.assertNotIn("+++", page["content"])

    def test_a_page_links_its_edit_button_to_its_file_on_the_forge(self):
        params = self.page("/docs/demo/guide/install/")["params"]
        self.assertIs(params["editable"], True)
        self.assertEqual(params["edit_url"], "https://forge.example/acme/demo/edit/main/docs/guide/install.md")

    def test_an_image_is_a_resource_published_under_the_page(self):
        page = self.page("/docs/demo/guide/install/")
        self.assertIn("/docs/demo/guide/install/img/plot.png", page["resources"])
        self.assertTrue((self.out / "docs/demo/guide/install/img/plot.png").is_file())

    def test_an_image_of_a_folder_above_is_a_resource_of_the_page_under_the_path_it_names(self):
        url = self.page("/docs/demo/guide/install/")["named"]["../img/shared.png"]
        self.assertTrue(url.startswith("/docs/demo/guide/install/"), url)
        self.assertEqual((self.out / url.lstrip("/")).read_text(), "png")

    def test_a_page_that_names_no_image_of_a_folder_above_carries_none(self):
        self.assertNotIn("../img/shared.png", self.page("/docs/demo/guide/front/")["named"])

    def test_an_image_of_each_type_is_a_resource(self):
        resources = self.page("/docs/demo/guide/install/")["resources"]
        for name in ("banner.avif", "diagram.bmp", "scan.tiff", "scan.tif", "favicon.ico", "photo.heic", "photo.heif"):
            self.assertIn(f"/docs/demo/guide/install/img/{name}", resources)

    def test_a_text_file_is_a_resource(self):
        self.assertIn("/docs/demo/guide/notes.txt", self.page("/docs/demo/guide/")["resources"])

    def test_a_file_of_a_type_the_site_does_not_publish_is_no_resource(self):
        self.assertNotIn("/docs/demo/conf.py", self.page("/docs/demo/")["resources"])

    def test_a_hidden_file_is_no_resource(self):
        self.assertNotIn("/docs/demo/guide/.hidden.png", self.page("/docs/demo/guide/")["resources"])

    def test_nothing_outside_the_docs_folder_becomes_a_page(self):
        self.assertFalse((self.out / "docs/demo/readme").exists())
        self.assertNotIn("outside the docs folder", self.page("/docs/demo/")["content"])

    def test_two_sources_build_side_by_side(self):
        page = self.page("/docs/other/start/")
        self.assertEqual(page["title"], "Start")
        self.assertEqual(self.page("/docs/other/")["title"], "Other")


# The glossary of a second source: the term of the demo source with the same text, and a term of its own.
OTHER_GLOSSARY = {
    "other/docs/start.md": "# Start\n\nSee [term A](glossary/term-a.md) and [the glossary](glossary/).\n",
    "other/docs/glossary/term-a.md": TOML,
    "other/docs/glossary/term-b.md": "# Term B\n\nSee [term A](term-a.md) and [the start](../start.md).\n",
    "other/docs/glossary/img/b.png": "png",
}

OTHER = {**DEMO, "name": "other", "title": "Other", "weight": 8, "repo_url": "https://forge.example/acme/other"}


class GlossaryTest(unittest.TestCase):
    """The docs section builds one glossary at /docs/glossary/ from the glossary folders of all docs sources (#33)."""

    @classmethod
    def setUpClass(cls):
        result, out = build_sources_fixture([DEMO, OTHER], {**TREE, **OTHER_GLOSSARY})
        if result.returncode != 0:
            raise AssertionError(f"The fixture failed to build:\n{result.stdout}{result.stderr}")
        cls.out = out

    def page(self, url):
        return docs_page(self.out, url)

    def test_the_glossary_is_a_section_of_the_docs_section(self):
        page = self.page("/docs/glossary/")
        self.assertEqual(page["kind"], "section")
        self.assertEqual(page["title"], "Glossary")

    def test_the_glossary_lists_the_terms_of_every_source(self):
        pages = self.page("/docs/glossary/")["pages"]
        self.assertEqual(sorted(pages), ["/docs/glossary/marked-up/", "/docs/glossary/term-a/", "/docs/glossary/term-b/"])

    def test_a_term_with_the_same_text_in_two_sources_is_one_page(self):
        page = self.page("/docs/glossary/term-a/")
        self.assertEqual(page["title"], "Term A")
        self.assertEqual(page["params"]["docs_source"], "demo")

    def test_no_source_builds_a_glossary_of_its_own(self):
        for source in ("demo", "other"):
            with self.subTest(source=source):
                self.assertFalse((self.out / "docs" / source / "glossary").exists())
                self.assertNotIn(f"/docs/{source}/glossary/", self.page(f"/docs/{source}/")["pages"])

    def test_a_term_links_another_term_and_a_page_of_its_source(self):
        content = self.page("/docs/glossary/term-b/")["content"]
        self.assertIn('<a href="/docs/glossary/term-a/">term A</a>', content)
        self.assertIn('<a href="/docs/other/start/">the start</a>', content)

    def test_a_page_of_a_source_links_a_term_and_the_glossary(self):
        content = self.page("/docs/other/start/")["content"]
        self.assertIn('<a href="/docs/glossary/term-a/">term A</a>', content)
        self.assertIn('<a href="/docs/glossary/">the glossary</a>', content)

    def test_a_term_carries_the_files_of_its_glossary_folder(self):
        self.assertTrue((self.out / "docs" / "glossary" / "term-b" / "img" / "b.png").is_file())

    def test_a_term_links_its_edit_button_to_its_file_in_the_first_source(self):
        self.assertEqual(
            self.page("/docs/glossary/term-a/")["params"]["edit_url"], "https://forge.example/acme/demo/edit/main/docs/glossary/term-a.md"
        )


# A source whose docs folder holds a file glossary.md and no glossary folder, beside the demo source's glossary folder.
OTHER_GLOSSARY_FILE = {
    "other/docs/start.md": "# Start\n\nSee [the words](glossary.md).\n",
    "other/docs/glossary.md": "# Words of the other tool\n\nText.\n",
}


class GlossaryFileTest(unittest.TestCase):
    """A file glossary.md of a docs source is a page of that source; only a glossary folder feeds /docs/glossary/ (#39)."""

    @classmethod
    def setUpClass(cls):
        result, out = build_sources_fixture([DEMO, OTHER], {**TREE, **OTHER_GLOSSARY_FILE})
        if result.returncode != 0:
            raise AssertionError(f"The fixture failed to build:\n{result.stdout}{result.stderr}")
        cls.out = out

    def page(self, url):
        return docs_page(self.out, url)

    def test_the_file_builds_below_its_source(self):
        page = self.page("/docs/other/glossary/")
        self.assertEqual(page["kind"], "page")
        self.assertEqual(page["title"], "Words of the other tool")
        self.assertIn("/docs/other/glossary/", self.page("/docs/other/")["pages"])

    def test_a_link_to_the_file_resolves_below_its_source(self):
        content = self.page("/docs/other/start/")["content"]
        self.assertIn('<a href="/docs/other/glossary/">the words</a>', content)

    def test_the_one_glossary_holds_only_the_glossary_folders(self):
        page = self.page("/docs/glossary/")
        self.assertEqual(page["title"], "Glossary")
        self.assertEqual(sorted(page["pages"]), ["/docs/glossary/marked-up/", "/docs/glossary/term-a/"])


# The home page renders the old routes of the build as purl/moves.html lists them.
MOVES_LAYOUT = {"home.html": '{{ partial "purl/moves.html" . | jsonify }}'}

# A source with neither a glossary folder nor a glossary.md.
PLAIN = {**DEMO, "name": "plain", "title": "Plain", "weight": 9, "repo_url": "https://forge.example/acme/plain"}
PLAIN_TREE = {"plain/docs/README.md": "# Plain\n\nText.\n"}

# A source whose glossary.md builds at its own /docs/words/glossary/ (#39), which is no old route.
WORDS = {**DEMO, "name": "words", "title": "Words", "weight": 10, "repo_url": "https://forge.example/acme/words"}
WORDS_TREE = {"words/docs/glossary.md": "# Words\n\nText.\n"}


class GlossaryMovesTest(unittest.TestCase):
    """The self-healing links move each glossary page a source built before the one glossary to its term (#39)."""

    @classmethod
    def setUpClass(cls):
        trees = {**TREE, **OTHER_GLOSSARY, **PLAIN_TREE, **WORDS_TREE}
        result, out = build_sources_fixture([DEMO, OTHER, PLAIN, WORDS], trees, layouts=MOVES_LAYOUT)
        if result.returncode != 0:
            raise AssertionError(f"The fixture failed to build:\n{result.stdout}{result.stderr}")
        cls.moves = json.loads((out / "index.html").read_text())

    def test_the_glossary_of_each_source_with_a_glossary_folder_moves_to_the_one_glossary(self):
        # A path below the old route moves to the same path below the new one: /docs/other/glossary/term-b/ to /docs/glossary/term-b/.
        expected = [{"from": f"/docs/{name}/glossary/", "to": "/docs/glossary/"} for name in ("demo", "other")]
        self.assertCountEqual(self.moves, expected)


class SourceGuardTest(unittest.TestCase):
    def assert_fails_naming(self, sources, trees, *names):
        result, _ = build_sources_fixture(sources, trees)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        for name in names:
            self.assertIn(name, output)

    def test_a_source_without_a_markdown_file_fails_the_build(self):
        self.assert_fails_naming([DEMO], {"demo/elsewhere/README.md": "# x\n"}, '"demo"', "docs-sources/demo/docs")

    def test_a_source_without_a_repository_url_fails_the_build(self):
        source = {key: value for key, value in DEMO.items() if key != "repo_url"}
        self.assert_fails_naming([source], TREE, '"demo"', "repo_url")

    def test_an_image_outside_the_docs_folder_fails_the_build_naming_the_page_and_the_path(self):
        trees = {**TREE, "demo/docs/guide/install.md": "# Install\n\n![Logo](../../logo.png)\n"}
        self.assert_fails_naming([DEMO], trees, "docs/guide/install.md", '"../../logo.png"', "outside the docs folder")

    def test_an_image_path_to_no_published_file_fails_the_build_naming_the_page_and_the_path(self):
        trees = {**TREE, "demo/docs/guide/install.md": "# Install\n\n![Missing](<../img/no such.png>)\n"}
        self.assert_fails_naming([DEMO], trees, "docs/guide/install.md", '"../img/no such.png"', "docs/img/no such.png")

    def test_an_image_path_in_code_fails_nothing(self):
        text = "# Install\n\n```md\n![Missing](../img/missing.png)\n```\n\nWrite `![x](../x.png)` for an image.\n"
        result, _ = build_sources_fixture([DEMO], {**TREE, "demo/docs/guide/install.md": text})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_term_with_differing_texts_in_two_sources_fails_the_build_naming_both_files(self):
        trees = {**TREE, **OTHER_GLOSSARY, "other/docs/glossary/term-a.md": "# Term A\n\nAnother text.\n"}
        self.assert_fails_naming(
            [DEMO, OTHER], trees, 'docs/glossary/term-a.md of the docs source "demo"', 'docs/glossary/term-a.md of the docs source "other"'
        )

    def test_a_source_named_glossary_fails_the_build(self):
        self.assert_fails_naming([{**DEMO, "name": "glossary"}], {f"glossary/{k.removeprefix('demo/')}": v for k, v in TREE.items()}, '"glossary"', "/docs/glossary/")

    def test_a_source_name_that_is_no_url_segment_fails_the_build(self):
        self.assert_fails_naming([{**DEMO, "name": "De mo"}], TREE, '"De mo"', "name")


class TemplateWiringTest(unittest.TestCase):
    """template/ fetches the docs sources before each build and mounts them as the fixture does."""

    def test_the_site_mounts_the_fetched_sources_as_assets(self):
        module = (TEMPLATE / "config" / "_default" / "module.yaml.jinja").read_text()
        mount = f"  - source: {DOCS_SOURCES_MOUNT['source']}\n    target: {DOCS_SOURCES_MOUNT['target']}\n"
        self.assertIn(mount, module)

    def test_the_site_configures_the_media_type_of_an_ico_image(self):
        hugo = (TEMPLATE / "config" / "_default" / "hugo.yaml.jinja").read_text()
        [(media_type, config)] = ICO_MEDIA_TYPE.items()
        suffixes = ", ".join(f'"{suffix}"' for suffix in config["suffixes"])
        self.assertRegex(hugo, rf'(?m)^mediaTypes:\n(?:  .*\n)*?  "{re.escape(media_type)}":\n    suffixes: \[{suffixes}\]$')

    def test_git_ignores_the_fetched_sources(self):
        path = "template/docs-sources/demo/docs/README.md"
        ignored = subprocess.run(
            ["git", "-C", str(support.ROOT), "check-ignore", "--no-index", "--", path],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        self.assertEqual(ignored.splitlines(), [path])

    def test_npm_runs_the_fetch_script(self):
        scripts = json.loads((TEMPLATE / "package.json").read_text())["scripts"]
        self.assertEqual(scripts["fetch-docs-sources"], "tsx scripts/fetch-docs-sources.ts")

    def test_every_build_context_fetches_the_sources_before_hugo(self):
        config = tomllib.loads((TEMPLATE / "netlify.toml").read_text())
        commands = {
            "production": config["build"]["command"],
            "deploy-preview": config["context"]["deploy-preview"]["command"],
            "branch-deploy": config["context"]["branch-deploy"]["command"],
        }
        for context, command in commands.items():
            self.assertTrue(command.startswith("npm run fetch-docs-sources && hugo "), f"{context}: {command}")


if __name__ == "__main__":
    unittest.main()

"""The hosting target: Netlify, with its function and rules, or a static host (#7)."""

import json
import re
import tomllib
import unittest

import support

NETLIFY_FILES = ["netlify.toml", "netlify/functions/purl-resolver.ts", "netlify/purl-handler.ts", "tests/netlify.test.ts", "layouts/index.redirects"]
NETLIFY_MODULE = "github.com/HugoBlox/kit/modules/integrations/netlify"


def home_outputs(hugo: str) -> list[str]:
    match = re.search(r"(?m)^  home: \[(.*)\]$", hugo)
    return [name.strip() for name in match.group(1).split(",")]


class NetlifyTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.site = self.stamp(blog_hosting="netlify")

    def test_has_the_netlify_files(self):
        self.assertEqual([name for name in NETLIFY_FILES if not (self.site / name).is_file()], [])

    def test_imports_the_netlify_module(self):
        self.assertIn(NETLIFY_MODULE, (self.site / "config" / "_default" / "module.yaml").read_text())

    def test_each_netlify_build_runs_the_steps_of_npm_run_build(self):
        config = tomllib.loads((self.site / "netlify.toml").read_text())
        build = json.loads((self.site / "package.json").read_text())["scripts"]["build"]
        commands = {
            "production": (config["build"]["command"], "$URL"),
            "deploy-preview": (config["context"]["deploy-preview"]["command"], "$DEPLOY_PRIME_URL"),
            "branch-deploy": (config["context"]["branch-deploy"]["command"], "$DEPLOY_PRIME_URL"),
        }
        for context, (command, url) in commands.items():
            self.assertEqual(command, build.replace("hugo --gc --minify", f"hugo --gc --minify -b {url}", 1), context)

    def test_the_home_writes_headers_and_redirects(self):
        outputs = home_outputs((self.site / "config" / "_default" / "hugo.yaml").read_text())
        self.assertEqual(outputs, ["HTML", "headers", "redirects", "backlinks", "purlmap", "LLM"])


class StaticTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.site = self.stamp(blog_hosting="static")

    def test_has_none_of_the_netlify_files(self):
        self.assertEqual([name for name in NETLIFY_FILES if (self.site / name).exists()], [])
        self.assertFalse((self.site / "netlify").exists())

    def test_imports_no_netlify_module(self):
        self.assertNotIn(NETLIFY_MODULE, (self.site / "config" / "_default" / "module.yaml").read_text())

    def test_the_home_writes_no_netlify_files(self):
        outputs = home_outputs((self.site / "config" / "_default" / "hugo.yaml").read_text())
        self.assertEqual(outputs, ["HTML", "backlinks", "purlmap", "LLM"])

    def test_keeps_the_pinned_hugo_version(self):
        self.assertRegex((self.site / "hugoblox.yaml").read_text(), r"hugo_version: '\d+\.\d+\.\d+'")


if __name__ == "__main__":
    unittest.main()

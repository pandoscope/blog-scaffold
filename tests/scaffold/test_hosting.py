"""The hosting target: Netlify, with its function and rules, or a static host (#7)."""

import json
import re
import tomllib
import unittest

import support

NETLIFY_FILES = [
    "netlify.toml",
    "netlify/functions/purl-resolver.ts",
    "netlify/purl-handler.ts",
    "netlify/package.json",
    "netlify/package-lock.json",
    "tests/netlify.test.ts",
    "layouts/index.redirects",
]
NETLIFY_MODULE = "github.com/HugoBlox/kit/modules/integrations/netlify"


def package_names(site) -> list[str]:
    """Return the names of the packages that any package.json or package-lock.json of `site` names, outside node_modules."""
    names = set()
    for path in site.rglob("package*.json"):
        if "node_modules" in path.parts or path.name not in ("package.json", "package-lock.json"):
            continue
        data = json.loads(path.read_text())
        for field in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            names.update(data.get(field, {}))
        for key, package in data.get("packages", {}).items():
            names.update(key.rsplit("node_modules/", 1)[-1:] if key else [])
            for field in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                names.update(package.get(field, {}))
    return sorted(names)


def required_modules(site) -> dict[str, str]:
    """Return the modules the go.mod of `site` requires, with their versions, in a require block or on a require line."""
    go_mod = (site / "go.mod").read_text()
    return dict(re.findall(r"^(?:require\s+|\s+)(github\.com/\S+)\s+(\S+)", go_mod, re.M))


def declared(package: dict) -> dict:
    """Return the dependencies a package.json, or the root entry of a lock, declares, by field."""
    fields = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
    return {field: package[field] for field in fields if field in package}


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

    def test_go_mod_requires_the_netlify_module(self):
        self.assertIn(NETLIFY_MODULE, required_modules(self.site))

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

    def test_the_function_has_a_package_of_its_own_with_the_netlify_types(self):
        package = json.loads((self.site / "netlify" / "package.json").read_text())
        self.assertIn("@netlify/functions", package["devDependencies"])

    def test_each_package_json_is_in_step_with_its_lock(self):
        for directory in [self.site, self.site / "netlify"]:
            with self.subTest(directory=directory.name):
                package = json.loads((directory / "package.json").read_text())
                lock = json.loads((directory / "package-lock.json").read_text())
                self.assertEqual(declared(lock["packages"][""]), declared(package))

    def test_the_site_s_own_package_names_no_netlify_package(self):
        site_package = json.loads((self.site / "package.json").read_text())
        self.assertEqual([name for name in declared(site_package).get("dependencies", {}) if "netlify" in name], [])

    @unittest.expectedFailure
    def test_the_home_writes_headers_and_redirects(self):
        outputs = home_outputs((self.site / "config" / "_default" / "hugo.yaml").read_text())
        self.assertEqual(outputs, ["HTML", "headers", "redirects", "backlinks", "purlmap", "LLM", "notfound"])


class StaticTest(support.StampTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.site = self.stamp(blog_hosting="static")

    def test_has_none_of_the_netlify_files(self):
        self.assertEqual([name for name in NETLIFY_FILES if (self.site / name).exists()], [])
        self.assertFalse((self.site / "netlify").exists())

    def test_names_no_netlify_package(self):
        self.assertNotEqual(package_names(self.site), [])
        self.assertEqual([name for name in package_names(self.site) if "netlify" in name], [])
        self.assertIn("github.com/HugoBlox/kit/modules/blox", required_modules(self.site))
        for name in ["go.mod", "go.sum"]:
            if (self.site / name).exists():
                self.assertNotIn(NETLIFY_MODULE, (self.site / name).read_text(), name)

    def test_package_json_is_in_step_with_its_lock(self):
        package = json.loads((self.site / "package.json").read_text())
        lock = json.loads((self.site / "package-lock.json").read_text())
        self.assertEqual(declared(lock["packages"][""]), declared(package))

    def test_has_the_same_package_json_and_lock_as_a_netlify_stamp(self):
        netlify = self.stamp("netlify", blog_hosting="netlify")
        for name in ["package.json", "package-lock.json"]:
            self.assertEqual((self.site / name).read_text(), (netlify / name).read_text(), name)

    def test_imports_no_netlify_module(self):
        self.assertNotIn(NETLIFY_MODULE, (self.site / "config" / "_default" / "module.yaml").read_text())

    @unittest.expectedFailure
    def test_the_home_writes_no_netlify_files(self):
        outputs = home_outputs((self.site / "config" / "_default" / "hugo.yaml").read_text())
        self.assertEqual(outputs, ["HTML", "backlinks", "purlmap", "LLM", "notfound"])

    def test_keeps_the_pinned_hugo_version(self):
        self.assertRegex((self.site / "hugoblox.yaml").read_text(), r"hugo_version: '\d+\.\d+\.\d+'")


if __name__ == "__main__":
    unittest.main()

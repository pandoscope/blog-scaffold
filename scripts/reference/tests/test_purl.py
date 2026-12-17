"""The self-healing links of template/ (#5): the build's map, ID pages and Netlify rules, as reference/ records them.

With $STAMP naming a built stamp of the Netlify host, the tests read the stamp's build and files instead (#10).
"""

import glob
import json
import os
import re
import tomllib
import unittest
from pathlib import Path
from urllib.parse import urlsplit

import support
from compare import read_reference
from stamp import built_stamp_under_test

REFERENCE = support.ROOT / "reference"
TEMPLATE = support.ROOT / "template"
WORKFLOW = support.ROOT / ".github" / "workflows" / "reference.yml"
ORIGIN = "https://example.org"
FUNCTION = "/.netlify/functions/purl-resolver"

IDS = {"72icepdm5", "72fzmb82r", "10.5555-example.12345678", "72fx4cdww"}

# The route of each section whose pages are not at /<section>/, by the route plan (#33).
ROUTES = {"posts": "/blog/"}


def recorded(name: str) -> str:
    """Return the file `name` of the record: of the stamp's build under $STAMP, else of reference/."""
    stamp = built_stamp_under_test()
    if stamp is None:
        return read_reference(REFERENCE)[name]
    return support.stamp_record(stamp)[name]


def persistent_ids() -> set[str]:
    """Return the persistent IDs of the pages the project includes: the stamp's under $STAMP, else the reference's."""
    stamp = built_stamp_under_test()
    if stamp is None:
        return IDS
    return support.content_ids(stamp)


def origin() -> str:
    """Return the scheme and host of the site: of the stamp's baseURL under $STAMP, else of the reference."""
    stamp = built_stamp_under_test()
    if stamp is None:
        return ORIGIN
    parts = urlsplit(support.base_url(stamp))
    return f"{parts.scheme}://{parts.netloc}"


def base_path() -> str:
    """Return the path of the site's baseURL: of the stamp under $STAMP, else of the reference."""
    stamp = built_stamp_under_test()
    if stamp is None:
        return "/"
    return urlsplit(support.base_url(stamp)).path


def source() -> Path:
    """Return the directory of the site's files: the stamp under $STAMP, else template/."""
    return built_stamp_under_test() or TEMPLATE


def content_stamp() -> Path:
    """Return the stamp whose content/ the build reads: the stamp under $STAMP, else the reference stamp."""
    return built_stamp_under_test() or support.reference_stamp()


def entries() -> list[dict]:
    return json.loads(recorded("purls.json"))["entries"]


def moves() -> list[dict]:
    return json.loads(recorded("purls.json"))["moves"]


# The old route and the new route of each section the route plan moved (#33), below the base path.
MOVED = {"posts": ("posts/", "blog/"), "series": ("series/", "blog/series/"), "articles": ("articles/", "kb/articles/")}


def parent(path: str) -> str:
    return path[: path.rstrip("/").rfind("/") + 1]


def redirect_rules() -> list[list[str]]:
    lines = [line.strip() for line in recorded("redirects.txt").splitlines()]
    return [line.split() for line in lines if line and not line.startswith("#")]


class MapTest(unittest.TestCase):
    def test_lists_every_page_with_a_persistent_id_the_project_included(self):
        self.assertEqual({entry["id"] for entry in entries()}, persistent_ids())

    def test_each_entry_names_its_canonical_path(self):
        urls = recorded("urls.txt").splitlines()
        for entry in entries():
            route = ROUTES.get(entry["section"], f"/{entry['section']}/")
            self.assertEqual(entry["path"], f"{route}{entry['slug']}/")
            self.assertIn(entry["path"], urls)

    def test_lists_the_old_route_of_each_section_the_route_plan_moved(self):
        sections = [section for section in MOVED if (content_stamp() / "content" / section).is_dir()]
        expected = [{"from": f"{base_path()}{MOVED[s][0]}", "to": f"{base_path()}{MOVED[s][1]}"} for s in sections]
        self.assertCountEqual(moves(), expected)

    def test_names_the_base_path(self):
        self.assertEqual(json.loads(recorded("purls.json"))["basePath"], base_path())


class IdPageTest(unittest.TestCase):
    def test_each_id_has_a_static_redirect_page_to_its_canonical_path(self):
        aliases = json.loads(recorded("aliases.json"))
        for entry in entries():
            self.assertEqual(aliases.get(f"{parent(entry['path'])}{entry['id']}/"), f"{origin()}{entry['path']}")

    def test_no_content_file_writes_an_alias_by_hand(self):
        written = [
            path.relative_to(content_stamp()).as_posix()
            for path in (content_stamp() / "content").rglob("*.md")
            if re.search(r"^aliases:", path.read_text().split("\n---", 1)[0], re.M)
        ]
        self.assertEqual(written, [])


class RedirectsTest(unittest.TestCase):
    def test_each_id_gets_a_forced_301_on_netlify(self):
        rules = redirect_rules()
        for entry in entries():
            self.assertIn([f"{parent(entry['path'])}{entry['id']}/", entry["path"], "301!"], rules)

    def test_each_parent_path_rewrites_to_the_function(self):
        rewrites = {rule[0] for rule in redirect_rules() if rule[1:] == [FUNCTION, "200"]}
        expected = {f"{parent(entry['path'])}*" for entry in entries()} | {f"{move['from']}*" for move in moves()}
        self.assertEqual(rewrites, expected)

    def test_no_rule_repeats(self):
        rules = [" ".join(rule) for rule in redirect_rules()]
        self.assertEqual(len(rules), len(set(rules)), rules)

    def test_every_redirect_stays_under_the_parent_path_of_its_target(self):
        for source, target, *_ in redirect_rules():
            if target != FUNCTION:
                self.assertEqual(parent(source), parent(target), f"{source} -> {target}")


class NotFoundPageTest(unittest.TestCase):
    def test_the_404_page_carries_the_map_and_the_heal_script(self):
        hook = (source() / "layouts" / "_partials" / "hooks" / "head-end" / "purl-heal.html").read_text()
        self.assertIn('id="purl-map"', hook)
        self.assertIn("js/purl/heal-page.ts", hook)


class NetlifyConfigTest(unittest.TestCase):
    def config(self) -> dict:
        return tomllib.loads((source() / "netlify.toml").read_text())

    def test_every_build_context_runs_the_validation(self):
        config = self.config()
        commands = {
            "production": config["build"]["command"],
            "deploy-preview": config["context"]["deploy-preview"]["command"],
            "branch-deploy": config["context"]["branch-deploy"]["command"],
        }
        for context, command in commands.items():
            self.assertIn("npm run validate-build", command, context)

    def test_the_deploy_preview_builds_future_pages_by_the_variable_validate_build_reads(self):
        preview = self.config()["context"]["deploy-preview"]
        self.assertEqual(preview["environment"]["HUGO_BUILDFUTURE"], "true")
        self.assertNotIn("--buildFuture", preview["command"])

    def test_routes_no_section_to_the_function_by_hand(self):
        by_hand = [rule for rule in self.config().get("redirects", []) if rule.get("to") == FUNCTION]
        self.assertEqual(by_hand, [])


class NpmTestTest(unittest.TestCase):
    def test_npm_test_runs_test_files_that_exist(self):
        script = json.loads((source() / "package.json").read_text())["scripts"]["test"]
        patterns = re.findall(r"'([^']+)'", script)
        self.assertNotEqual(patterns, [], script)
        for pattern in patterns:
            self.assertNotEqual(glob.glob(pattern, root_dir=source()), [], pattern)


@unittest.skipIf(os.environ.get("STAMP"), "the CI workflow of the scaffold, which a stamp does not carry")
class ContinuousIntegrationTest(unittest.TestCase):
    def test_ci_runs_the_template_tests(self):
        workflow = WORKFLOW.read_text()
        self.assertRegex(workflow, r"working-directory: template\n\s+run: npm ci --no-audit --no-fund && npm test")

    def test_ci_validates_a_build_under_a_base_path_with_the_language_in_a_directory(self):
        workflow = WORKFLOW.read_text()
        self.assertIn("HUGO_DEFAULTCONTENTLANGUAGEINSUBDIR: true", workflow)
        self.assertIn("--baseURL https://example.org/blog/", workflow)
        self.assertIn("npm run validate-build", workflow)


if __name__ == "__main__":
    unittest.main()

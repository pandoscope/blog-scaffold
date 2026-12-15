"""A stamp builds into a working blog with the pinned Hugo, and its self-healing links validate (#7).

Needs Copier, the pinned Hugo ($HUGO), npm and Go, as the reference build does.
"""

import subprocess
import unittest

import support
from build import check_hugo, find_hugo, find_npm, pinned_hugo_version


def run(command: list[str], cwd, env: dict | None = None) -> subprocess.CompletedProcess:
    import os

    return subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, env={**os.environ, **(env or {})}
    )


class BuildTestCase(support.StampTestCase):
    def build(self, **answers):
        """Render a stamp with `answers`, install its packages, build it and validate the build; return the stamp."""
        site = self.stamp(**answers)
        hugo = find_hugo(None)
        check_hugo(hugo, pinned_hugo_version(support.TEMPLATE))
        npm = find_npm(None)
        for command in [[npm, "ci", "--no-audit", "--no-fund"], [hugo, "--gc", "--minify"], [npm, "run", "validate-build"]]:
            result = run(command, site)
            self.assertEqual(result.returncode, 0, f"{command} failed in a stamp of {answers}:\n{result.stdout}{result.stderr}")
        return site


class DefaultBuildTest(BuildTestCase, unittest.TestCase):
    def test_the_default_stamp_builds_and_validates(self):
        site = self.build()
        public = site / "public"
        for page in ["index.html", "posts/index.html", "series/index.html", "articles/index.html", "purls.json", "_redirects"]:
            self.assertTrue((public / page).is_file(), page)
        self.assertFalse((public / "projects").exists())
        self.assertFalse((public / "publications").exists())


class StaticBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_static_stamp_builds_and_validates_without_netlify_files(self):
        public = self.build(blog_hosting="static") / "public"
        self.assertTrue((public / "purls.json").is_file())
        self.assertFalse((public / "_redirects").exists())
        self.assertFalse((public / "_headers").exists())


class LanguagesBuildTest(BuildTestCase, unittest.TestCase):
    def test_a_stamp_with_two_languages_builds_and_validates(self):
        public = self.build(blog_languages="en-us, de-de") / "public"
        self.assertTrue((public / "index.html").is_file())
        self.assertTrue((public / "de" / "index.html").is_file())


if __name__ == "__main__":
    unittest.main()

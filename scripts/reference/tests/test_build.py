"""Build template/ with the pinned Hugo version."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import support
from build import HugoError, build_site, check_hugo, find_hugo, find_npm, install_packages, pinned_hugo_version


class PinnedVersionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_reads_hugo_version_from_netlify_toml(self):
        support.write_template(self.tmp, hugo_version="0.140.1")
        self.assertEqual(pinned_hugo_version(self.tmp), "0.140.1")

    def test_this_repository_pins_0_159_2(self):
        self.assertEqual(pinned_hugo_version(support.ROOT / "template"), "0.159.2")

    def test_missing_netlify_toml_fails(self):
        with self.assertRaisesRegex(HugoError, "netlify.toml"):
            pinned_hugo_version(self.tmp)

    def test_missing_hugo_version_fails(self):
        (self.tmp / "netlify.toml").write_text('[build]\n  command = "hugo"\n')
        with self.assertRaisesRegex(HugoError, "HUGO_VERSION"):
            pinned_hugo_version(self.tmp)


class FindHugoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = {key: os.environ.get(key) for key in ("HUGO", "PATH")}

    def tearDown(self):
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_explicit_path_wins(self):
        hugo = support.fake_hugo(self.tmp, self.tmp)
        os.environ["HUGO"] = "/nowhere/hugo"
        self.assertEqual(find_hugo(hugo), hugo)

    def test_hugo_variable_comes_next(self):
        hugo = support.fake_hugo(self.tmp, self.tmp)
        os.environ["HUGO"] = hugo
        self.assertEqual(find_hugo(None), hugo)

    def test_path_comes_last(self):
        support.fake_hugo(self.tmp, self.tmp)
        os.environ.pop("HUGO", None)
        os.environ["PATH"] = str(self.tmp)
        self.assertEqual(find_hugo(None), str(self.tmp / "hugo"))

    def test_missing_hugo_fails(self):
        os.environ.pop("HUGO", None)
        os.environ["PATH"] = str(self.tmp)
        with self.assertRaisesRegex(HugoError, "hugo"):
            find_hugo(None)

    def test_explicit_path_that_is_no_executable_fails(self):
        with self.assertRaisesRegex(HugoError, "/nowhere/hugo"):
            find_hugo("/nowhere/hugo")


class FindNpmTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = {key: os.environ.get(key) for key in ("NPM", "PATH")}

    def tearDown(self):
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_explicit_path_wins(self):
        npm = support.fake_npm(self.tmp)
        os.environ["NPM"] = "/nowhere/npm"
        self.assertEqual(find_npm(npm), npm)

    def test_npm_variable_comes_next(self):
        npm = support.fake_npm(self.tmp)
        os.environ["NPM"] = npm
        self.assertEqual(find_npm(None), npm)

    def test_path_comes_last(self):
        support.fake_npm(self.tmp)
        os.environ.pop("NPM", None)
        os.environ["PATH"] = str(self.tmp)
        self.assertEqual(find_npm(None), str(self.tmp / "npm"))

    def test_missing_npm_fails(self):
        os.environ.pop("NPM", None)
        os.environ["PATH"] = str(self.tmp)
        with self.assertRaisesRegex(HugoError, "npm"):
            find_npm(None)

    def test_explicit_path_that_is_no_executable_fails(self):
        with self.assertRaisesRegex(HugoError, "/nowhere/npm"):
            find_npm("/nowhere/npm")


class InstallPackagesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.work = self.tmp / "work"
        self.work.mkdir()
        self.npm = support.fake_npm(self.tmp)

    def log(self):
        return json.loads((self.tmp / "npm-log.json").read_text())

    def test_runs_npm_ci_in_the_work_dir(self):
        install_packages(self.work, self.npm)
        self.assertEqual(self.log(), {"args": ["ci", "--no-audit", "--no-fund"], "cwd": str(self.work.resolve())})
        self.assertTrue((self.work / "node_modules" / ".installed").is_file())

    def test_failed_install_fails_with_npm_output(self):
        os.environ["FAKE_NPM_FAIL"] = "1"
        with self.assertRaisesRegex(HugoError, "lockfile out of sync"):
            install_packages(self.work, self.npm)


class CheckHugoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_accepts_pinned_extended(self):
        hugo = support.fake_hugo(self.tmp, self.tmp)
        check_hugo(hugo, "0.136.5")

    def test_rejects_other_version(self):
        other = support.PINNED.replace("v0.136.5-", "v0.136.50-")
        hugo = support.fake_hugo(self.tmp, self.tmp, version=other)
        with self.assertRaisesRegex(HugoError, "v0.136.50"):
            check_hugo(hugo, "0.136.5")

    def test_rejects_standard_edition(self):
        standard = support.PINNED.replace("+extended", "")
        hugo = support.fake_hugo(self.tmp, self.tmp, version=standard)
        with self.assertRaisesRegex(HugoError, "extended"):
            check_hugo(hugo, "0.136.5")


class BuildSiteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.template = self.tmp / "template"
        support.write_template(self.template)
        (self.template / ".gitignore").write_text("/public/\n")
        (self.template / "public").mkdir()
        (self.template / "public" / "stale.html").write_text("stale")
        subprocess.run(["git", "init", "-q", str(self.template)], check=True)
        self.site = self.tmp / "site"
        support.write_site(self.site)
        self.hugo = support.fake_hugo(self.tmp, self.site)
        self.npm = support.fake_npm(self.tmp)
        self.out = self.tmp / "out"

    def log(self):
        return json.loads((self.tmp / "hugo-log.json").read_text())

    def test_builds_with_production_flags_into_out_dir(self):
        build_site(self.template, self.hugo, self.out, self.npm)
        self.assertEqual(self.log()["args"], ["--gc", "--minify", "--destination", str(self.out)])
        self.assertEqual((self.out / "purls.json").read_text(), support.PURLS)

    def test_runs_hugo_without_the_docs_switch_by_default(self):
        build_site(self.template, self.hugo, self.out, self.npm)
        self.assertIsNone(self.log()["docs"])

    def test_passes_the_given_variables_to_hugo(self):
        build_site(self.template, self.hugo, self.out, self.npm, env={"HUGO_PARAMS_DOCS_ENABLE": "true"})
        self.assertEqual(self.log()["docs"], "true")
        self.assertNotIn("HUGO_PARAMS_DOCS_ENABLE", os.environ)

    def test_builds_a_copy_without_ignored_files(self):
        build_site(self.template, self.hugo, self.out, self.npm)
        log = self.log()
        self.assertNotEqual(Path(log["cwd"]).resolve(), self.template.resolve())
        self.assertIn("content.md", log["files"])
        self.assertNotIn("public/stale.html", log["files"])

    def test_installs_the_packages_in_the_copy_before_hugo_runs(self):
        build_site(self.template, self.hugo, self.out, self.npm)
        npm_log = json.loads((self.tmp / "npm-log.json").read_text())
        self.assertEqual(npm_log["cwd"], self.log()["cwd"])
        self.assertIn("node_modules/.installed", self.log()["files"])

    def test_failed_install_stops_the_build(self):
        os.environ["FAKE_NPM_FAIL"] = "1"
        with self.assertRaisesRegex(HugoError, "lockfile out of sync"):
            build_site(self.template, self.hugo, self.out, self.npm)
        self.assertFalse((self.tmp / "hugo-log.json").exists())

    def test_failed_build_fails_with_hugo_output(self):
        os.environ["FAKE_HUGO_FAIL"] = "1"
        with self.assertRaisesRegex(HugoError, "template broke"):
            build_site(self.template, self.hugo, self.out, self.npm)


if __name__ == "__main__":
    unittest.main()

"""The tests of the healing, the aliases (#5) and the docs section (#8) read the built stamp that $STAMP names (#10)."""

import json
import os
import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import support
import test_aliases
import test_purl
import test_reference
from extract import ExtractError
from stamp import StampError, built_stamp_under_test

PROJECT = textwrap.dedent(
    """\
    ---
    title: A project
    params:
      purl:
        slug: a-project
        id: 72abcdefg
    draft: false
    ---
    Body with a line
        id: not-front-matter
    """
)

HOME = textwrap.dedent(
    """\
    ---
    title: Home
    sections:
      - block: collection
        id: publications
    ---
    """
)


def write_stamp(stamp: Path, base_url: str = "https://example.net/blog/") -> None:
    """Write a built stamp to `stamp`: its config, two content pages, its layouts and the small built docs site as public/."""
    config = stamp / "config" / "_default"
    config.mkdir(parents=True)
    (config / "hugo.yaml").write_text(f'title: A blog\nbaseURL: "{base_url}" # Website URL\n')
    (stamp / "content" / "projects" / "a-project").mkdir(parents=True)
    (stamp / "content" / "projects" / "a-project" / "_index.md").write_text(PROJECT)
    (stamp / "content" / "_index.md").write_text(HOME)
    (stamp / "layouts").mkdir()
    support.write_docs_site(stamp / "public")


class BuiltStampTestCase(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.stamp = self.work / "stamp"
        write_stamp(self.stamp)

    def under_stamp(self, stamp: Path | str):
        return mock.patch.dict(os.environ, {"STAMP": str(stamp)})


class BuiltStampUnderTestTest(BuiltStampTestCase):
    def test_returns_the_stamp_that_stamp_names(self):
        with self.under_stamp(self.stamp):
            self.assertEqual(built_stamp_under_test(), self.stamp)

    def test_returns_none_when_stamp_is_unset(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("STAMP", None)
            self.assertIsNone(built_stamp_under_test())

    def test_returns_none_when_stamp_is_empty(self):
        with self.under_stamp(""):
            self.assertIsNone(built_stamp_under_test())

    def test_a_stamp_without_a_build_fails_naming_it(self):
        shutil.rmtree(self.stamp / "public")
        with self.under_stamp(self.stamp):
            with self.assertRaisesRegex(StampError, f"STAMP={self.stamp} names no built stamp"):
                built_stamp_under_test()

    def test_a_stamp_that_names_no_directory_fails_naming_it(self):
        missing = self.work / "missing"
        with self.under_stamp(missing):
            with self.assertRaisesRegex(StampError, f"STAMP={missing} names no built stamp"):
                built_stamp_under_test()


class ContentIdsTest(BuiltStampTestCase):
    def test_returns_the_persistent_id_of_each_page_from_its_front_matter(self):
        self.assertEqual(support.content_ids(self.stamp), {"72abcdefg"})

    def test_returns_nothing_for_a_stamp_without_persistent_ids(self):
        (self.stamp / "content" / "projects" / "a-project" / "_index.md").write_text("---\ntitle: A project\n---\n")
        self.assertEqual(support.content_ids(self.stamp), set())


class BaseUrlTest(BuiltStampTestCase):
    def test_returns_the_base_url_of_the_stamps_config(self):
        self.assertEqual(support.base_url(self.stamp), "https://example.net/blog/")

    def test_a_config_without_a_base_url_fails_naming_the_file(self):
        config = self.stamp / "config" / "_default" / "hugo.yaml"
        config.write_text("title: A blog\n")
        with self.assertRaisesRegex(ValueError, f"config={config}"):
            support.base_url(self.stamp)


class StampRecordTest(BuiltStampTestCase):
    def test_records_the_build_in_public(self):
        record = support.stamp_record(self.stamp)
        self.assertEqual(record["purls.json"], json.dumps(json.loads(support.PURLS), indent=2) + "\n")
        self.assertEqual(record["redirects.txt"], support.REDIRECTS)
        self.assertEqual(record["llms.txt"], support.LLMS)


class StampDocsRecordTest(BuiltStampTestCase):
    def test_records_the_urls_the_docs_pages_and_llms_txt_of_the_build(self):
        record = support.stamp_docs_record(self.stamp)
        self.assertIn("/docs/install/\n", record["urls.txt"])
        self.assertIn("/docs/install/", json.loads(record["docs.json"]))
        self.assertEqual(record["llms.txt"], support.LLMS)
        self.assertIn("jsonld/index.json", record)

    def test_leaves_out_the_netlify_rules_and_the_map(self):
        record = support.stamp_docs_record(self.stamp)
        self.assertNotIn("redirects.txt", record)
        self.assertNotIn("purls.json", record)

    def test_records_a_build_of_the_static_host_without_redirects(self):
        (self.stamp / "public" / "_redirects").unlink()
        self.assertEqual(support.stamp_docs_record(self.stamp)["llms.txt"], support.LLMS)

    def test_a_build_without_llms_txt_fails_naming_it(self):
        (self.stamp / "public" / "llms.txt").unlink()
        with self.assertRaisesRegex(ExtractError, "lacks the docs section: docs pages=True llms.txt=False"):
            support.stamp_docs_record(self.stamp)

    def test_a_build_without_docs_pages_fails_naming_them(self):
        shutil.rmtree(self.stamp / "public" / "docs")
        with self.assertRaisesRegex(ExtractError, "lacks the docs section: docs pages=False llms.txt=True"):
            support.stamp_docs_record(self.stamp)


class PurlTestsTest(BuiltStampTestCase):
    """test_purl.py reads the stamp under $STAMP, the reference and template/ without it."""

    def test_reads_the_record_of_the_stamps_build(self):
        with self.under_stamp(self.stamp):
            self.assertEqual(test_purl.recorded("redirects.txt"), support.REDIRECTS)

    def test_expects_the_persistent_ids_of_the_stamps_content(self):
        with self.under_stamp(self.stamp):
            self.assertEqual(test_purl.persistent_ids(), {"72abcdefg"})

    def test_expects_the_origin_and_the_base_path_of_the_stamps_base_url(self):
        with self.under_stamp(self.stamp):
            self.assertEqual(test_purl.origin(), "https://example.net")
            self.assertEqual(test_purl.base_path(), "/blog/")

    def test_reads_the_files_and_the_content_of_the_stamp(self):
        with self.under_stamp(self.stamp):
            self.assertEqual(test_purl.source(), self.stamp)
            self.assertEqual(test_purl.content_stamp(), self.stamp)

    def test_without_stamp_reads_the_reference_and_template(self):
        with self.under_stamp(""):
            self.assertEqual(test_purl.recorded("redirects.txt"), (test_purl.REFERENCE / "redirects.txt").read_text())
            self.assertEqual(test_purl.persistent_ids(), test_purl.IDS)
            self.assertEqual((test_purl.origin(), test_purl.base_path()), (test_purl.ORIGIN, "/"))
            self.assertEqual(test_purl.source(), test_purl.TEMPLATE)


class AliasTestsTest(BuiltStampTestCase):
    """test_aliases.py builds with the layouts and the config of the stamp under $STAMP."""

    def test_builds_with_the_layouts_and_the_config_of_the_stamp(self):
        with self.under_stamp(self.stamp):
            self.assertEqual(test_aliases.layouts_source(), self.stamp / "layouts")
            self.assertEqual(test_aliases.config_stamp(), self.stamp)

    def test_without_stamp_builds_with_the_layouts_of_template(self):
        with self.under_stamp(""):
            self.assertEqual(test_aliases.layouts_source(), test_aliases.TEMPLATE / "layouts")


class DocsSwitchOnTestsTest(BuiltStampTestCase):
    """DocsSwitchOnTest of test_reference.py reads the stamp's build under $STAMP, reference/docs-on/ without it."""

    def test_reads_the_stamps_build_as_the_build_with_the_docs_switch_on(self):
        with self.under_stamp(self.stamp):
            record = test_reference.docs_on_record()
        self.assertEqual(record["docs-on/llms.txt"], support.LLMS)
        self.assertIn("/docs/install/", json.loads(record["docs-on/docs.json"]))
        self.assertNotIn("llms.txt", record)

    def test_reads_the_build_of_a_stamp_of_the_static_host(self):
        (self.stamp / "public" / "_redirects").unlink()
        with self.under_stamp(self.stamp):
            self.assertEqual(test_reference.docs_on_record()["docs-on/llms.txt"], support.LLMS)

    def test_expects_the_origin_of_the_stamps_base_url(self):
        with self.under_stamp(self.stamp):
            self.assertEqual(test_reference.docs_on_origin(), "https://example.net")

    def test_expects_posts_only_of_a_stamp_with_a_posts_section(self):
        with self.under_stamp(self.stamp):
            self.assertFalse(test_reference.docs_on_has_posts())
            (self.stamp / "content" / "posts").mkdir()
            self.assertTrue(test_reference.docs_on_has_posts())

    def test_without_stamp_reads_reference_docs_on(self):
        with self.under_stamp(""):
            record = test_reference.docs_on_record()
            self.assertEqual(test_reference.docs_on_origin(), "https://example.org")
            self.assertTrue(test_reference.docs_on_has_posts())
        self.assertEqual(record["docs-on/llms.txt"], (test_reference.REFERENCE / "docs-on" / "llms.txt").read_text())


if __name__ == "__main__":
    unittest.main()

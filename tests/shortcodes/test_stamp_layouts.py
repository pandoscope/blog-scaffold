"""The tests of the shortcodes run against the layouts of a stamp when $STAMP_LAYOUTS names them (#10)."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support

PAGE = "---\ntitle: Marker\n---\n\n{{< stamp-marker >}}\n"


class StampLayoutsTest(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)

    def test_builds_with_the_layouts_that_stamp_layouts_names(self):
        layouts = self.work / "stamp" / "layouts"
        shutil.copytree(support.TEMPLATE / "layouts", layouts)
        (layouts / "_shortcodes" / "stamp-marker.html").write_text("a layout of the stamp")
        with mock.patch.dict(os.environ, {"STAMP_LAYOUTS": str(layouts)}):
            result = support.run_hugo(self.work / "build", files={"content/posts/marker/index.md": PAGE})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        page = self.work / "build" / "public" / "posts" / "marker" / "index.html"
        self.assertIn("a layout of the stamp", page.read_text())

    def test_a_stamp_layouts_that_names_no_directory_fails_naming_it(self):
        missing = self.work / "no-stamp" / "layouts"
        with mock.patch.dict(os.environ, {"STAMP_LAYOUTS": str(missing)}):
            with self.assertRaisesRegex(support.StampError, f"STAMP_LAYOUTS={missing}"):
                support.run_hugo(self.work / "build")


if __name__ == "__main__":
    unittest.main()

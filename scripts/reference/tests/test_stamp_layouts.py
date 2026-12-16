"""The tests of the link hook (#8) run against the layouts of a stamp when $STAMP_LAYOUTS names them (#10)."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hugo_fixture import TEMPLATE, build_fixture, page
from stamp import StampError


class StampLayoutsTest(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)

    def test_builds_with_the_link_hook_of_the_layouts_that_stamp_layouts_names(self):
        layouts = self.work / "layouts"
        shutil.copytree(TEMPLATE / "layouts", layouts)
        (layouts / "_markup" / "render-link.html").write_text("a link hook of the stamp")
        with mock.patch.dict(os.environ, {"STAMP_LAYOUTS": str(layouts)}):
            result, out = build_fixture({"start.md": page("Start", "[guide](guide.md)")})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("a link hook of the stamp", (out / "start" / "index.html").read_text())

    def test_a_stamp_layouts_that_names_no_directory_fails_naming_it(self):
        missing = self.work / "layouts"
        with mock.patch.dict(os.environ, {"STAMP_LAYOUTS": str(missing)}):
            with self.assertRaisesRegex(StampError, f"STAMP_LAYOUTS={missing}"):
                build_fixture({"start.md": page("Start", "text")})


if __name__ == "__main__":
    unittest.main()

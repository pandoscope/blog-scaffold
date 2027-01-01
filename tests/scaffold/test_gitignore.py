"""A stamp's .gitignore leaves a blog's PNG images to git (#56)."""

import subprocess
import unittest

import support

# Where a blog puts its images: at the top of content/ and of assets/, beside a post and in the media folder.
IMAGES = [
    "content/banner.png",
    "content/posts/example-post-part-one/photo.png",
    "assets/banner.png",
    "assets/media/avatar.png",
]


class PngImageTest(support.StampTestCase, unittest.TestCase):
    @unittest.expectedFailure
    def test_git_takes_a_png_image_below_content_and_assets(self):
        site = self.stamp()
        for name in IMAGES:
            (site / name).write_bytes(b"png")
        # core.excludesFile is off, so that the stamp's own .gitignore alone decides what git ignores.
        git = ["git", "-C", str(site), "-c", "core.excludesFile=/dev/null"]
        command = [*git, "ls-files", "-z", "--others", "--exclude-standard", "--", "content", "assets"]
        untracked = subprocess.run(command, check=True, capture_output=True, text=True).stdout.split("\0")
        self.assertEqual([name for name in IMAGES if name not in untracked], [], "git ignores these images of the blog")


if __name__ == "__main__":
    unittest.main()

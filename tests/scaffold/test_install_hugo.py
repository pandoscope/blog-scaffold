"""The Hugo installer of a stamp chooses the archive of the machine it runs on (#32).

Each test runs template/scripts/install-hugo.sh with a `uname` that names a machine
and a `curl` that records what it was asked for and fails, so no test reaches the network.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import support

INSTALLER = support.TEMPLATE / "scripts" / "install-hugo.sh"

VERSION = "9.8.7"

FAKE_UNAME = """#!/bin/sh
case "$1" in
  -s) echo "$FAKE_KERNEL" ;;
  -m) echo "$FAKE_MACHINE" ;;
  *) echo "fake uname: unexpected argument $1" >&2; exit 2 ;;
esac
"""

FAKE_CURL = """#!/bin/sh
echo "$@" >> "$CURL_LOG"
exit 22
"""


class InstallHugoTest(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        bin_dir = self.work / "bin"
        bin_dir.mkdir()
        for name, text in [("uname", FAKE_UNAME), ("curl", FAKE_CURL)]:
            (bin_dir / name).write_text(text)
            (bin_dir / name).chmod(0o755)
        self.curl_log = self.work / "curl.log"
        self.path = os.pathsep.join([str(bin_dir), os.environ["PATH"]])

    def install(self, kernel: str, machine: str) -> subprocess.CompletedProcess:
        """Run the installer as if on the machine `kernel`-`machine`; return its process."""
        env = {**os.environ, "PATH": self.path, "FAKE_KERNEL": kernel, "FAKE_MACHINE": machine, "CURL_LOG": str(self.curl_log)}
        command = ["bash", str(INSTALLER), VERSION, str(self.work / "hugo")]
        return subprocess.run(command, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)

    def requested(self) -> str:
        return self.curl_log.read_text() if self.curl_log.exists() else ""

    def test_downloads_the_archive_of_a_linux_machine_it_supports(self):
        for machine, archive in [
            ("x86_64", f"hugo_extended_{VERSION}_linux-amd64.tar.gz"),
            ("aarch64", f"hugo_extended_{VERSION}_linux-arm64.tar.gz"),
            ("arm64", f"hugo_extended_{VERSION}_linux-arm64.tar.gz"),
        ]:
            with self.subTest(machine=machine):
                self.curl_log.unlink(missing_ok=True)
                result = self.install("Linux", machine)
                self.assertNotIn("installs Hugo for", result.stderr)
                self.assertIn(f"/releases/download/v{VERSION}/{archive}", self.requested().splitlines()[0])

    def test_refuses_any_other_machine_with_its_name_and_downloads_nothing(self):
        for kernel, machine in [("Linux", "armv7l"), ("Linux", "i686"), ("Darwin", "arm64"), ("Darwin", "x86_64")]:
            with self.subTest(machine=f"{kernel}-{machine}"):
                self.curl_log.unlink(missing_ok=True)
                result = self.install(kernel, machine)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"machine={kernel}-{machine}", result.stderr)
                self.assertIn("Linux-x86_64", result.stderr)
                self.assertIn("Linux-aarch64", result.stderr)
                self.assertEqual(self.requested(), "")


if __name__ == "__main__":
    unittest.main()

"""Build the example site of the citation shortcodes with the pinned Hugo, and read its pages."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SITE = HERE / "site"
TEMPLATE = ROOT / "template"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts" / "reference"))
sys.path.insert(0, str(ROOT / "scripts" / "scaffold"))

import html_tree  # noqa: E402
from build import check_hugo, find_hugo, pinned_hugo_version  # noqa: E402
from stamp import StampError, layouts_under_test  # noqa: E402,F401


class BuildError(Exception):
    """Hugo exited non-zero on the example site."""


def run_hugo(work: Path, params: dict | None = None, files: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """Build a copy of the example site, with the layouts of template/ under its own, into `work`/public.

    $STAMP_LAYOUTS, when set, names the layouts of a stamp to build with in place of those of template/ (#10).

    Params:
        work: an empty directory that receives the copy of the site and its build.
        params: site parameters laid over those of site/hugo.yaml,
            e.g. {"bibliography": {"linkDOI": False}}.
        files: further files of the site, each path relative to the site's root mapped to its content.
    Returns:
        Hugo's completed process, with its output in stdout and stderr.
    Errors:
        HugoError when Hugo ($HUGO, else hugo on PATH) is missing
        or not the extended edition of the version template/netlify.toml pins;
        StampError when $STAMP_LAYOUTS names no directory.
    """
    hugo = find_hugo(None)
    check_hugo(hugo, pinned_hugo_version(TEMPLATE))
    site = work / "site"
    # The layouts of template/ go in first and the site's own over them:
    # template/ overrides layouts of modules/blox such as single.html,
    # and the tests read each page in the bare frame of the site's own layouts.
    shutil.copytree(layouts_under_test(TEMPLATE), site / "layouts")
    shutil.copytree(SITE, site, dirs_exist_ok=True)
    for name, content in (files or {}).items():
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    configs = ["hugo.yaml"]
    if params:
        (site / "params.json").write_text(json.dumps({"params": params}))
        configs.append("params.json")
    command = [hugo, "--config", ",".join(configs), "--destination", str(work / "public")]
    return subprocess.run(command, cwd=site, capture_output=True, text=True, stdin=subprocess.DEVNULL)


class Site:
    """A build of the example site; its directory lives as long as the object."""

    def __init__(self, work: tempfile.TemporaryDirectory):
        self._work = work
        self.public = Path(work.name) / "public"

    def page(self, url: str) -> html_tree.Element:
        """Return the parsed page that serves `url`, e.g. "/posts/citations/".

        Errors:
            AssertionError naming the file when the build has no such page.
        """
        path = self.public / url.strip("/") / "index.html"
        if not path.is_file():
            raise AssertionError(f"The example site has no page url={url}: {path} is missing")
        return html_tree.parse(path.read_text())


def build(params: dict | None = None, files: dict[str, str] | None = None) -> Site:
    """Build the example site as run_hugo does, and return the build.

    Errors:
        HugoError as run_hugo raises it;
        BuildError with Hugo's output when the build fails.
    """
    work = tempfile.TemporaryDirectory()
    result = run_hugo(Path(work.name), params, files)
    if result.returncode != 0:
        work.cleanup()
        raise BuildError(f"Hugo failed on the example site: exit={result.returncode}\n{result.stdout}{result.stderr}")
    return Site(work)


def failed_build(params: dict | None = None, files: dict[str, str] | None = None) -> str:
    """Build the example site as run_hugo does, expecting Hugo to fail.

    Returns:
        Hugo's output.
    Errors:
        AssertionError when the build succeeds.
    """
    with tempfile.TemporaryDirectory() as work:
        result = run_hugo(Path(work), params, files)
    if result.returncode == 0:
        raise AssertionError(f"Hugo built the example site, expected it to fail; params={params} files={sorted(files or {})}")
    return result.stdout + result.stderr

"""A small Hugo site with the layouts of template/, built by the pinned Hugo.

Tests of the site's own templates build it instead of template/:
it needs no Hugo module, no npm package and no network.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path

import support
from build import check_hugo, find_hugo, pinned_hugo_version

TEMPLATE = support.ROOT / "template"

CONFIG = """\
baseURL: https://example.org/
disableKinds: [taxonomy, term, rss, sitemap, robotstxt, 404]
"""

# Each page renders its content only, so a test reads the links its Markdown makes.
PAGE_LAYOUT = "{{ .Content }}\n"


def pinned_hugo() -> str:
    """Return the Hugo binary of $HUGO or PATH, checked against the version template/ pins.

    Errors:
        HugoError when Hugo is missing, or is not the pinned extended edition.
    """
    hugo = find_hugo(None)
    check_hugo(hugo, pinned_hugo_version(TEMPLATE))
    return hugo


def write_fixture(site: Path, content: dict[str, str]) -> None:
    """Write a site to `site`: template/layouts/, a page layout and `content`.

    Params:
        content: path under content/ mapped to the file's text.
    """
    shutil.copytree(TEMPLATE / "layouts", site / "layouts")
    for kind in ("home", "list", "single"):
        (site / "layouts" / f"{kind}.html").write_text(PAGE_LAYOUT)
    (site / "hugo.yaml").write_text(CONFIG)
    for name, text in content.items():
        path = site / "content" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def build_fixture(content: dict[str, str]) -> tuple[subprocess.CompletedProcess, Path]:
    """Build a fixture site of `content` with the pinned Hugo.

    Returns:
        Hugo's completed process, whose output names any error,
        and the directory Hugo built into.
    Errors:
        HugoError when the pinned Hugo is missing.
    """
    hugo = pinned_hugo()
    site = Path(tempfile.mkdtemp())
    write_fixture(site, content)
    out = site / "public"
    command = [hugo, "--source", str(site), "--destination", str(out)]
    result = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return result, out


def page(front_matter_title: str, body: str) -> str:
    """Return a Markdown file with a title in its front matter and `body`."""
    return f"---\ntitle: {front_matter_title}\n---\n{body}\n"

"""A small Hugo site with the layouts of template/, built by the pinned Hugo.

Tests of the site's own templates build it instead of template/:
it needs no Hugo module, no npm package and no network.
"""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import support
from build import check_hugo, find_hugo, pinned_hugo_version
from stamp import layouts_under_test

TEMPLATE = support.ROOT / "template"

CONFIG = """\
baseURL: https://example.org/
disableKinds: [taxonomy, term, sitemap, robotstxt, 404]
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

    $STAMP_LAYOUTS, when set, names the layouts of a stamp to write in place of template/layouts/ (#10).

    Params:
        content: path under content/ mapped to the file's text.
    Errors:
        StampError when $STAMP_LAYOUTS names no directory.
    """
    shutil.copytree(layouts_under_test(TEMPLATE), site / "layouts")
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
        HugoError when the pinned Hugo is missing;
        StampError when $STAMP_LAYOUTS names no directory.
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


# The mount of template/config/_default/module.yaml.jinja that makes the fetched docs sources assets (#9);
# test_docs_sources.py checks that the template carries it.
DOCS_SOURCES_MOUNT = {"source": "docs-sources", "target": "assets/extdocs"}

# The media type of template/config/_default/hugo.yaml.jinja that lets the content adapter publish an ICO image (#9);
# test_docs_sources.py checks that the template carries it.
ICO_MEDIA_TYPE = {"image/vnd.microsoft.icon": {"suffixes": ["ico"]}}

# Each docs page renders as JSON: what the content adapter set, and the page's content.
DOCS_LAYOUT = """\
{{- $resources := slice -}}
{{- $named := dict -}}
{{- range .Resources }}{{ $resources = $resources | append .RelPermalink }}{{ $named = merge $named (dict .Name .RelPermalink) }}{{ end -}}
{{- $pages := slice -}}
{{- range .Pages }}{{ $pages = $pages | append .RelPermalink }}{{ end -}}
{{- $date := "" -}}
{{- if not .Date.IsZero }}{{ $date = .Date.Format "2006-01-02" }}{{ end -}}
{{- dict "kind" .Kind "title" .Title "linkTitle" .LinkTitle "weight" .Weight "description" .Description
  "date" $date "params" .Params "resources" $resources "named" $named "pages" $pages "content" .Content | jsonify -}}
"""


def build_sources_fixture(
    sources: list[dict], trees: dict[str, str], content: dict[str, str] | None = None, layouts: dict[str, str] | None = None
) -> tuple[subprocess.CompletedProcess, Path]:
    """Build a fixture site with the docs switch on, whose docs come from the trees of docs sources.

    The site holds template/layouts/ and the content adapter of template/content/docs/,
    and mounts docs-sources/ as template/ does.
    Each page under /docs/ renders as JSON with its kind, title, link title, weight, description,
    date, params, resources, its resources by name, child pages and content.

    Params:
        sources: the list of params.docs.sources, one mapping per source.
        trees: path under docs-sources/ mapped to the file's text, e.g. "demo/docs/README.md".
        content: path under content/ mapped to the file's text, beside the adapter.
        layouts: path under layouts/ mapped to the file's text, written over the fixture's layouts,
            e.g. a home.html that renders a partial of a test.
    Returns:
        Hugo's completed process, whose output names any error,
        and the directory Hugo built into.
    Errors:
        HugoError when the pinned Hugo is missing;
        StampError when $STAMP_LAYOUTS names no directory.
    """
    hugo = pinned_hugo()
    site = Path(tempfile.mkdtemp())
    write_fixture(site, content or {})
    adapter = TEMPLATE / "content" / "docs" / "_content.gotmpl"
    (site / "content" / "docs").mkdir(parents=True, exist_ok=True)
    shutil.copy2(adapter, site / "content" / "docs" / "_content.gotmpl")
    for kind in ("single", "list"):
        (site / "layouts" / "docs").mkdir(exist_ok=True)
        (site / "layouts" / "docs" / f"{kind}.html").write_text(DOCS_LAYOUT)
    for name, text in (layouts or {}).items():
        path = site / "layouts" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    config = {
        "baseURL": "https://example.org/",
        "disableKinds": ["taxonomy", "term", "sitemap", "robotstxt", "404"],
        "params": {"docs": {"enable": True, "sources": sources}},
        "mediaTypes": ICO_MEDIA_TYPE,
        "module": {
            "mounts": [
                {"source": "content", "target": "content"},
                {"source": "layouts", "target": "layouts"},
                {"source": "assets", "target": "assets"},
                DOCS_SOURCES_MOUNT,
            ]
        },
    }
    (site / "hugo.yaml").unlink()
    (site / "hugo.json").write_text(json.dumps(config))
    for name, text in trees.items():
        path = site / "docs-sources" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    out = site / "public"
    command = [hugo, "--source", str(site), "--destination", str(out)]
    result = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return result, out


def docs_page(out: Path, url: str) -> dict:
    """Return the JSON a page of build_sources_fixture rendered at `url`, e.g. "/docs/demo/"."""
    return json.loads((out / url.strip("/") / "index.html").read_text())

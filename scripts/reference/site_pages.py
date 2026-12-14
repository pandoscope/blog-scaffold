"""The pages of a built site, shared by the extractors."""

import json
import re
from pathlib import Path

ALIAS_TARGET = re.compile(r"""<meta http-equiv=["']?refresh["']? content=["']0; url=([^"']+)["']""")


def page_url(site_dir: Path, path: Path) -> str:
    """Return the URL that serves `path`: a directory's index.html is the directory."""
    relative = path.relative_to(site_dir).as_posix()
    if relative == "index.html":
        return "/"
    if relative.endswith("/index.html"):
        return "/" + relative.removesuffix("index.html")
    return "/" + relative


def html_pages(site_dir: Path) -> list[tuple[str, str]]:
    """Return (URL, HTML) of every HTML page, sorted by URL."""
    pages = [(page_url(site_dir, path), path.read_text()) for path in site_dir.rglob("*.html")]
    return sorted(pages)


def dump_json(data) -> str:
    """Return `data` as indented JSON with a final newline, as the reference files hold it."""
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"

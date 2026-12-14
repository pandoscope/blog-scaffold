"""Extract the docs section and llms.txt of a built site (#8)."""

import re
from pathlib import Path

from site_pages import ALIAS_TARGET, dump_json, html_pages

# The theme lays out every page under content/docs/ as a docs page, by the section's name.
DOCS_PREFIX = "/docs/"
TITLE = re.compile(r"<title>(.*?)</title>", re.S)
ANCHOR = re.compile(r"<a\s([^>]*)>")
HREF = re.compile(r"""(?:^|\s)href=(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
NAV_LINK = re.compile(r"""(?:^|\s)class=(?:"[^"]*\bnav-link\b[^"]*"|nav-link(?=[\s>]|$))""")
SIDEBAR = re.compile(r"""<aside class=["']?hb-sidebar-container[\s"'>].*?</aside>""", re.S)
MAIN = re.compile(r"<main[\s>].*?</main>", re.S)


def _hrefs(html: str, only_nav_links: bool = False) -> list[str]:
    """Return the href of each anchor in `html`, in order; only those of class nav-link when asked."""
    hrefs = []
    for attributes in ANCHOR.findall(html):
        if only_nav_links and not NAV_LINK.search(attributes):
            continue
        match = HREF.search(attributes)
        if match:
            hrefs.append(next(group for group in match.groups() if group is not None))
    return hrefs


def _first(pattern: re.Pattern, html: str) -> str:
    """Return the first match of `pattern` in `html`, or "" when there is none."""
    match = pattern.search(html)
    return match.group(0) if match else ""


def docs_pages(site_dir: Path) -> str | None:
    """Return docs.json: each docs page's title, main menu, sidebar and links.

    Params:
        site_dir: the built site.
    Returns:
        JSON mapping the URL of each page under /docs/ that is not an alias page to
        "title", the text of its <title>;
        "menu", the hrefs of the main menu's nav-link anchors;
        "sidebar", the hrefs of the theme's docs sidebar;
        "links", the hrefs inside <main>, which hold the links of the page's Markdown.
        A part the page lacks is "" or an empty list.
        None when the site has no docs page.
    """
    pages = {}
    for url, html in html_pages(site_dir):
        if not url.startswith(DOCS_PREFIX) or ALIAS_TARGET.search(html):
            continue
        title = TITLE.search(html)
        pages[url] = {
            "title": title.group(1).strip() if title else "",
            "menu": _hrefs(html, only_nav_links=True),
            "sidebar": _hrefs(_first(SIDEBAR, html)),
            "links": _hrefs(_first(MAIN, html)),
        }
    if not pages:
        return None
    return dump_json(pages)


def llms_text(site_dir: Path) -> str | None:
    """Return the site's /llms.txt as it is served.

    Returns:
        The text of llms.txt at the site's root; None when the site has none.
    """
    path = site_dir / "llms.txt"
    if not path.is_file():
        return None
    return path.read_text()

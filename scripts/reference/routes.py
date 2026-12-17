"""The route plan of a stamp (#33), and the links of a build that leave it.

The plan, as the principal set it:

    /                          home page
    /blog/                     post list, with RSS
    /blog/<slug>/              one post
    /blog/series/<slug>/       series overview (its posts stay at /blog/<slug>/)
    /kb/articles/<slug>/       knowledge base: concepts, people
    /docs/<repo>/<path>/       docs of the docs sources
    /docs/glossary/<term>/     one glossary for all docs sources
    /tags/<tag>/  /authors/<slug>/
    /llms.txt  /robots.txt  sitemap

and, when the stamp has them, the projects at /projects/ and the publications at /publications/.
"""

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

# The routes of every stamp, as paths below the base path of the base URL.
# A list route also has its pages, <route>page/<n>/, and its feed, <route>index.xml.
PLAN = [
    r"/",
    # A post is any slug but series, which is the series list.
    r"/blog/(?:(?!series/)[^/]+/)?",
    r"/blog/series/(?:[^/]+/)?",
    r"/kb/articles/(?:[^/]+/)?",
    r"/docs/glossary/(?:.+/)?",
    # The docs section's own pages and the docs of each source, whose glossary pages are the one glossary's.
    r"/docs/(?:(?!glossary/)[^/]+/(?!glossary/)(?:.+/)?)?",
    r"/tags/(?:[^/]+/)?",
    r"/authors/(?:[^/]+/)?",
    r"/llms\.txt",
    r"/robots\.txt",
    r"/sitemap\.xml",
]

# DECISION:SCOPE — The publications keep the route of their types, /publication_types/<type>/, beside /publications/:
# the ticket keeps their top-level routes as they are. Alternative: move the types below /publications/.
SECTION_ROUTES = {
    "projects": [r"/projects/(?:[^/]+/)?"],
    "publications": [r"/publications/(?:[^/]+/)?", r"/publication_types/(?:[^/]+/)?"],
}

# The files of the theme that a page loads or links, which are no route of the plan.
THEME_FILES = re.compile(r"/(?:css|js|dist|media|pagefind)/.*|/404\.html")

PAGER = re.compile(r"page/\d+/$")


def plan(sections: list[str]) -> list[re.Pattern]:
    """Return the routes of the plan of a stamp with `sections`, each a pattern a whole path matches.

    Params:
        sections: the answer blog_sections of the stamp; projects and publications add their routes.
    Returns:
        The patterns of PLAN, and of SECTION_ROUTES for each of `sections` that has an entry there.
    """
    routes = list(PLAN)
    for section in sections:
        routes.extend(SECTION_ROUTES.get(section, []))
    return [re.compile(route) for route in routes]


def route_of(path: str) -> str | None:
    """Return the route a link's path names, or None for a file of the theme.

    Params:
        path: the path of a link below the base path, starting with "/", without query or fragment.
    Returns:
        None when the path is a file of the theme (THEME_FILES);
        the path itself when it ends in "/" or is a file of the site's root, such as /llms.txt;
        else the folder of the file, e.g. "/blog/" for /blog/index.xml and "/blog/a/" for /blog/a/plot.png;
        without the trailing page/<n>/ of a list's pages.
    """
    if THEME_FILES.fullmatch(path):
        return None
    route = path
    last = path.rsplit("/", 1)[1]
    if last and path.count("/") > 1:
        route = path[: len(path) - len(last)]
    elif last and "." not in last:
        route = f"{path}/"
    return PAGER.sub("", route)


REFRESH = re.compile(r"\d+\s*;\s*url=(\S+)", re.I)


class _Links(HTMLParser):
    """Collect the values of the href, src and content attributes of an HTML page.

    The content of a refresh, "0; url=<URL>", gives its URL.
    """

    def __init__(self):
        super().__init__()
        self.values: list[str] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src", "content") and value:
                refresh = REFRESH.fullmatch(value.strip())
                self.values.append(refresh.group(1) if refresh else value)


def internal_path(link: str, base_url: str) -> str | None:
    """Return the path below the base path that `link` names on the site, or None for a link elsewhere.

    Params:
        link: a URL as a page writes it: absolute, root-relative, or relative to the page.
        base_url: the stamp's base URL, e.g. "https://example.org/" or "https://example.org/blog/".
    Returns:
        The path with a leading "/", without query and fragment, below the base URL's path;
        None for a link to another host or scheme, a link outside the base path,
        and a relative link without a leading "/" (a fragment, or a value that is no URL).
    """
    base = urlsplit(base_url)
    parts = urlsplit(link)
    if parts.scheme or parts.netloc:
        if (parts.scheme, parts.netloc) != (base.scheme, base.netloc):
            return None
    elif not parts.path.startswith("/") or parts.path.startswith("//"):
        return None
    if not parts.path.startswith(base.path):
        return None
    return "/" + parts.path[len(base.path) :]


def site_links(public: Path) -> dict[str, list[str]]:
    """Return the links of a build: of each HTML page, of the sitemap, of llms.txt and of robots.txt.

    Params:
        public: Hugo's publish directory.
    Returns:
        Each file's path relative to `public` mapped to the links it holds, in order:
        the href, src and content attributes of an HTML page, the <loc> of a sitemap,
        the URLs of llms.txt, and the Sitemap line of robots.txt.
    """
    found = {}
    for file in sorted(public.rglob("*")):
        name = file.relative_to(public).as_posix()
        if file.suffix == ".html":
            parser = _Links()
            parser.feed(file.read_text(errors="replace"))
            found[name] = parser.values
        elif re.fullmatch(r"(?:.+/)?sitemap\.xml", name):
            found[name] = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", file.read_text())
        elif name == "llms.txt":
            found[name] = re.findall(r"\]\(([^)\s]+)\)", file.read_text())
        elif name == "robots.txt":
            found[name] = re.findall(r"^Sitemap:\s*(\S+)", file.read_text(), re.M)
    return found


def stray_links(public: Path, base_url: str, sections: list[str]) -> list[str]:
    """Return each link of a build to a route outside the plan.

    Params:
        public: Hugo's publish directory.
        base_url: the base URL the build was made with.
        sections: the answer blog_sections of the stamp.
    Returns:
        One line per stray link, "<file>: <link> (route <route>)", in the order of the files; empty when every link keeps to the plan.
    """
    routes = plan(sections)
    stray = []
    for name, links in site_links(public).items():
        for link in links:
            path = internal_path(link, base_url)
            route = None if path is None else route_of(path)
            if route is not None and not any(pattern.fullmatch(route) for pattern in routes):
                stray.append(f"{name}: {link} (route {route})")
    return stray

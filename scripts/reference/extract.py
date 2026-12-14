"""Extract the recorded parts of a built site."""

import json
import re
from pathlib import Path

ALIAS_TARGET = re.compile(r"""<meta http-equiv=["']?refresh["']? content=["']0; url=([^"']+)["']""")
INLINE_CITATION = r"""<cite class=["']?inline-citation(?:-number)?["'\s>].*?</cite>"""
BIBLIOGRAPHY = r"""<section class=["']?bibliography["'\s>].*?</section>"""
# A <style> block that styles a class of the citation or bibliography shortcode.
CITATION_STYLE = r"""<style\b[^>]*>(?:(?!</style>).)*?\.(?:inline-citation|bibliography)\b(?:(?!</style>).)*</style>"""
CITATION_FRAGMENT = re.compile(f"{INLINE_CITATION}|{BIBLIOGRAPHY}|{CITATION_STYLE}", re.S)
JSONLD = re.compile(r"""<script type=["']?application/ld\+json["']?>(.*?)</script>""", re.S)
PATH_TOKEN = re.compile(r"^[\w.-]+(/[\w.-]+)+$")


class ExtractError(Exception):
    """A built site lacks a part the record needs, or holds a malformed one."""


def _url(site_dir: Path, path: Path) -> str:
    """Return the URL that serves `path`: a directory's index.html is the directory."""
    relative = path.relative_to(site_dir).as_posix()
    if relative == "index.html":
        return "/"
    if relative.endswith("/index.html"):
        return "/" + relative.removesuffix("index.html")
    return "/" + relative


def _pages(site_dir: Path) -> list[tuple[str, str]]:
    """Return (URL, HTML) of every HTML page, sorted by URL."""
    pages = [(_url(site_dir, path), path.read_text()) for path in site_dir.rglob("*.html")]
    return sorted(pages)


def _dump(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def url_list(site_dir: Path) -> str:
    """Return every URL the site serves, one path per line, sorted.

    A directory's index.html is listed as the directory, e.g. "/posts/".
    """
    urls = sorted(_url(site_dir, path) for path in site_dir.rglob("*") if path.is_file())
    return "".join(f"{url}\n" for url in urls)


def purls(site_dir: Path) -> str:
    """Return purls.json, indented.

    Errors:
        ExtractError when the site has no purls.json.
    """
    path = site_dir / "purls.json"
    if not path.is_file():
        raise ExtractError(f"The build in site_dir={site_dir} has no purls.json")
    return _dump(json.loads(path.read_text()))


def alias_pages(site_dir: Path) -> str:
    """Return the alias pages as JSON, each alias URL mapped to its target.

    An alias page is an HTML page whose meta refresh redirects at once.
    """
    aliases = {}
    for url, html in _pages(site_dir):
        match = ALIAS_TARGET.search(html)
        if match:
            aliases[url] = match.group(1)
    return _dump(aliases)


def citation_markup(site_dir: Path) -> str:
    """Return the inline citations, bibliography and their style blocks of each page that has any.

    Each page starts with an HTML comment naming its URL,
    followed by its inline citations, its bibliography section
    and the <style> blocks that style them, one per line in the order of the page.
    """
    blocks = []
    for url, html in _pages(site_dir):
        fragments = CITATION_FRAGMENT.findall(html)
        if fragments:
            blocks.append("\n".join([f"<!-- {url} -->", *fragments]) + "\n")
    return "".join(blocks)


def _jsonld_name(url: str) -> str:
    """Return the record name of a page's JSON-LD: the page's path under jsonld/.

    "/" and "/posts/a/" become "jsonld/index.json" and "jsonld/posts/a/index.json";
    "/404.html" becomes "jsonld/404.html.json".
    """
    if url.endswith("/"):
        return f"jsonld{url}index.json"
    return f"jsonld{url}.json"


def jsonld(site_dir: Path) -> dict[str, str]:
    """Return the JSON-LD blocks of every page that is not an alias page, one file per page.

    Returns:
        A record name per page, from _jsonld_name, mapped to the page's blocks as JSON.
        A page without JSON-LD maps to an empty list.
    Errors:
        ExtractError naming the URL when a block is not valid JSON.
    """
    # DECISION:SCOPE — One file per page, so each file stays under the repository's 10000-token cap:
    # on modules/blox v0.12.0 a single jsonld.json holds about 12800 tokens (#3).
    pages = {}
    for url, html in _pages(site_dir):
        if ALIAS_TARGET.search(html):
            continue
        blocks = []
        for block in JSONLD.findall(html):
            try:
                blocks.append(json.loads(block))
            except json.JSONDecodeError as error:
                raise ExtractError(f"Invalid JSON-LD on url={url}: {error}\n{block}") from error
        pages[_jsonld_name(url)] = _dump(blocks)
    return pages


def npm_script_files(template_dir: Path) -> str:
    """Return, as JSON, the files each npm script names and whether each exists.

    Errors:
        ExtractError when package.json is missing.
    """
    package = template_dir / "package.json"
    if not package.is_file():
        raise ExtractError(f"No package.json in template_dir={template_dir}")
    scripts = json.loads(package.read_text()).get("scripts", {})
    named = {}
    for name in sorted(scripts):
        paths = [token for token in scripts[name].split() if PATH_TOKEN.match(token)]
        named[name] = {path: (template_dir / path).is_file() for path in paths}
    return _dump(named)


def record(site_dir: Path, template_dir: Path) -> dict[str, str]:
    """Return the record of a built site: reference file name, relative to reference/, mapped to content."""
    # DECISION:SCOPE — npm-scripts.json is not build output. It is recorded so the
    # known defect of package.json (#1) can be part of the reference as the ticket asks.
    return {
        "urls.txt": url_list(site_dir),
        "purls.json": purls(site_dir),
        "aliases.json": alias_pages(site_dir),
        "citations.html": citation_markup(site_dir),
        "npm-scripts.json": npm_script_files(template_dir),
        **jsonld(site_dir),
    }

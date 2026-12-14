"""Extract the recorded parts of a built site."""

from pathlib import Path


class ExtractError(Exception):
    """A built site lacks a part the record needs, or holds a malformed one."""


def url_list(site_dir: Path) -> str:
    """Return every URL the site serves, one path per line, sorted.

    A directory's index.html is listed as the directory, e.g. "/posts/".
    """
    raise NotImplementedError


def purls(site_dir: Path) -> str:
    """Return purls.json, indented.

    Errors:
        ExtractError when the site has no purls.json.
    """
    raise NotImplementedError


def alias_pages(site_dir: Path) -> str:
    """Return the alias pages as JSON, each alias URL mapped to its target.

    An alias page is an HTML page whose meta refresh redirects at once.
    """
    raise NotImplementedError


def citation_markup(site_dir: Path) -> str:
    """Return the inline citations and bibliography of each page that has any.

    Each page starts with an HTML comment naming its URL,
    followed by its inline citations and its bibliography section, one per line.
    """
    raise NotImplementedError


def jsonld(site_dir: Path) -> str:
    """Return the JSON-LD blocks of every page that is not an alias page, as JSON.

    A page without JSON-LD maps to an empty list.

    Errors:
        ExtractError naming the URL when a block is not valid JSON.
    """
    raise NotImplementedError


def npm_script_files(template_dir: Path) -> str:
    """Return, as JSON, the files each npm script names and whether each exists.

    Errors:
        ExtractError when package.json is missing.
    """
    raise NotImplementedError


def record(site_dir: Path, template_dir: Path) -> dict[str, str]:
    """Return the record of a built site: reference file name mapped to content."""
    raise NotImplementedError

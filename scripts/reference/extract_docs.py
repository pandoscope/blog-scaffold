"""Extract the docs section and llms.txt of a built site."""

from pathlib import Path


def docs_pages(site_dir: Path) -> str | None:
    """Return docs.json: each docs page's title, main menu, sidebar and links.

    Returns:
        JSON mapping each URL under /docs/ to its parts; None when the site has no docs page.
    """
    raise NotImplementedError


def llms_text(site_dir: Path) -> str | None:
    """Return the site's /llms.txt; None when the site has none."""
    raise NotImplementedError

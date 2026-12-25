"""Render stamps of the scaffold with Copier, and read their files."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEMPLATE = ROOT / "template"
COPIER_YML = ROOT / "copier.yml"
sys.path.insert(0, str(ROOT / "scripts" / "scaffold"))
sys.path.insert(0, str(ROOT / "scripts" / "reference"))

from stamp import StampError, find_copier, render_stamp, stage_scaffold  # noqa: E402

# The questions without a default.
REQUIRED = {
    "blog_title": "Example Blog",
    "blog_base_url": "https://example.org/",
    "blog_author": "Pando",
}

ANSWERS_FILE = ".copier-answers.blog.yml"

# The identity of the commits the tests make, which a runner has none of.
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Scaffold Test",
    "GIT_AUTHOR_EMAIL": "scaffold-test@example.org",
    "GIT_COMMITTER_NAME": "Scaffold Test",
    "GIT_COMMITTER_EMAIL": "scaffold-test@example.org",
}

# The sections of blog_sections, in the order of the question, and its default.
ALL_SECTIONS = ["posts", "series", "articles", "projects", "publications"]
DEFAULT_SECTIONS = ["posts", "series", "articles"]


class StampTestCase:
    """A mixin that renders stamps into a temporary directory, removed after each test."""

    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)

    def stamp(self, name: str = "stamp", **answers) -> Path:
        """Render a stamp with REQUIRED and `answers` into a new directory of the work directory; return it."""
        dest = self.work / name
        render_stamp(dest, {**REQUIRED, **answers}, find_copier(None))
        return dest


def copier_run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Run Copier with `args` and no terminal; return the finished process, whatever its exit code."""
    return subprocess.run(
        [find_copier(None), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
    )


def git(cwd: Path, *args: str) -> None:
    """Run git with `args` in `cwd` with the tests' identity; raise CalledProcessError when it exits non-zero."""
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env={**os.environ, **GIT_ENV})


def questions() -> list[str]:
    """Return the names of the questions of copier.yml: its top-level keys without a leading underscore."""
    return [name for name in re.findall(r"^([A-Za-z][\w]*):", COPIER_YML.read_text(), re.M)]


def choice_values(question: str) -> list:
    """Return the values of the choices of `question` in copier.yml, in order.

    Reads a choices list of plain values and a choices mapping of label to value;
    a double-quoted value is read as JSON.
    Errors:
        ValueError naming the question when copier.yml has no such question or it offers no choices.
    """
    block = re.search(rf"^{question}:\n((?:[ \t].*\n|\n)*)", COPIER_YML.read_text(), re.M)
    choices = block and re.search(r"^  choices:\n((?:    .*\n)*)", block.group(1), re.M)
    if not choices:
        raise ValueError(f"copier.yml offers no choices for question={question}")
    values = []
    for line in choices.group(1).splitlines():
        item = line.strip()
        if item.startswith("- "):
            value = item[2:].strip()
        else:
            value = item.partition(":")[2].strip()
        values.append(json.loads(value) if value.startswith('"') else value)
    return values


def yaml_scalar(text: str, dotted: str) -> str | None:
    """Return the scalar at `dotted` in a block-style YAML mapping.

    Reads only nested `key: value` mappings, enough for the site's config files.
    A double-quoted value is read as JSON, which the stamp's quoting writes; a single-quoted one is unquoted.
    Returns None when a key on the path is missing.
    """
    keys = dotted.split(".")
    depth = 0
    indent = -1
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        current = len(line) - len(line.lstrip())
        if depth and current <= indent:
            return None
        match = re.match(r"\s*([\w-]+):(.*)$", line)
        if not match or match.group(1) != keys[depth]:
            continue
        indent = current
        depth += 1
        if depth == len(keys):
            value = match.group(2).strip()
            if value.startswith('"'):
                return json.JSONDecoder().raw_decode(value)[0]
            value = re.sub(r"\s+#.*$", "", value)
            if value.startswith("'"):
                return value[1:-1].replace("''", "'")
            return value
    return None


def top_level_keys(text: str) -> list[str]:
    """Return the top-level keys of a block-style YAML mapping."""
    return re.findall(r"^([\w-]+):", text, re.M)


def menu_names(text: str) -> list[str]:
    """Return the names of the entries of menus.yaml, in order."""
    return re.findall(r"^\s*- name: (.+)$", text, re.M)


def front_matter(text: str) -> tuple[str, str]:
    """Split a Markdown file with YAML front matter into the front matter and the body."""
    match = re.match(r"---\n(.*?)\n---\n?(.*)\Z", text, re.S)
    if not match:
        raise ValueError(f"No front matter in text={text[:80]!r}")
    return match.group(1), match.group(2)


__all__ = ["StampError", "stage_scaffold"]

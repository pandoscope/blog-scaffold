"""Shared fixtures: a small built site, a fake Hugo binary, and the stamp the reference is built from."""

import atexit
import functools
import json
import os
import re
import shutil
import sys
import tempfile
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "scaffold"))


@functools.cache
def reference_stamp() -> Path:
    """Render template/ with the reference answers, once per test run; return the stamp.

    Errors:
        StampError when Copier ($COPIER or PATH) is missing or fails.
    """
    from record import ANSWERS
    from stamp import find_copier, render_stamp

    work = Path(tempfile.mkdtemp())
    atexit.register(shutil.rmtree, work, ignore_errors=True)
    render_stamp(work / "stamp", json.loads(ANSWERS.read_text()), find_copier(None), ROOT)
    return work / "stamp"


@functools.cache
def stamp_record(stamp: Path) -> dict[str, str]:
    """Return the record of the build of `stamp`, as extract.build_record makes it of `stamp`/public (#10).

    Errors:
        ExtractError when the build lacks purls.json or _redirects.
    """
    from extract import build_record

    return build_record(stamp / "public")


@functools.cache
def stamp_docs_record(stamp: Path) -> dict[str, str]:
    """Return the files of the record of `stamp`/public that the tests of the docs section read (#10).

    They are urls.txt, the JSON-LD of each page, docs.json and llms.txt, as extract.build_record makes them;
    the record leaves out purls.json and _redirects, which a stamp of the static host does not write.

    Errors:
        ExtractError when the build has no docs page or no llms.txt, or holds malformed JSON-LD.
    """
    from extract import ExtractError, jsonld, url_list
    from extract_docs import docs_pages, llms_text

    public = stamp / "public"
    docs = docs_pages(public)
    llms = llms_text(public)
    if docs is None or llms is None:
        raise ExtractError(f"The build in site_dir={public} lacks the docs section: docs pages={docs is not None} llms.txt={llms is not None}")
    return {"urls.txt": url_list(public), **jsonld(public), "docs.json": docs, "llms.txt": llms}


# The id of a params.purl mapping in block-style YAML front matter.
PURL_ID = re.compile(r"^([ \t]*)purl:\n(?:\1[ \t]+\w+:.*\n)*?\1[ \t]+id:[ \t]*(\S+)", re.M)


def content_ids(stamp: Path) -> set[str]:
    """Return the persistent ID of each page under `stamp`/content, from params.purl.id of its front matter."""
    ids = set()
    for path in (stamp / "content").rglob("*.md"):
        front_matter = path.read_text().split("\n---", 1)[0]
        ids.update(match.group(2) for match in PURL_ID.finditer(front_matter))
    return ids


BASE_URL = re.compile(r"""^baseURL:[ \t]*["']?([^"'\s#]+)""", re.M)


def base_url(stamp: Path) -> str:
    """Return the baseURL of `stamp`/config/_default/hugo.yaml.

    Errors:
        ValueError naming the file when it sets no baseURL.
    """
    config = stamp / "config" / "_default" / "hugo.yaml"
    match = BASE_URL.search(config.read_text())
    if match is None:
        raise ValueError(f"No baseURL in config={config}")
    return match.group(1)


POST = textwrap.dedent(
    """\
    <!doctype html><html><head><script type=application/ld+json>{"@type":"BlogPosting","name":"Two"}</script>
    </head><body><p>See <cite class=inline-citation itemscope><a href=x>a paper</a>
    <sup class=cite-num><a href=#ref-a>1</a></sup></cite><style>.inline-citation{font-style:normal}</style> and
    <cite class=inline-citation-number itemscope><sup class=cite-num><a href=#ref-b>2</a></sup></cite><style>.inline-citation{font-style:normal}</style>.</p>
    <section class=bibliography itemscope><h2>References</h2><ol><li id=ref-a><cite class=ref-content>A</cite></li>
    <li id=ref-b><cite class=ref-content>B</cite></li></ol></section><style>.bibliography{margin-top:2rem}</style><style>.x{}</style></body></html>
    """
)

HOME = (
    "<!doctype html><html><head>"
    '<script type="application/ld+json">{"@type":"WebSite"}</script>'
    '<script type=application/ld+json>[{"@type":"Person"}]</script>'
    "</head><body>home</body></html>"
)

TAGS = "<!doctype html><html><head></head><body>tags</body></html>"

ALIAS = (
    "<!doctype html><html lang=en-us><head><title>https://example.org/posts/two--id/</title>"
    '<meta http-equiv=refresh content="0; url=https://example.org/posts/two--id/"></head></html>'
)

PURLS = '[{"id":"id","section":"posts","slug":"two--id"}]'

DOCS_PAGE = (
    "<!doctype html><html><head><title>Install | Example</title></head><body>"
    "<nav><a class=nav-link href=/posts/>Blog</a><a href=/ class=logo>Example</a>"
    '<a class="nav-link active" href="/docs/">Docs</a></nav>'
    '<aside class="hb-sidebar-container lg:sticky"><a href=/docs/>Docs</a>'
    '<a class=hb-docs-link href="/docs/install/">Install</a></aside>'
    "<main class=prose><p><a href=/docs/>up</a> and <a href='/docs/install/#run-it'>self</a></p></main>"
    "</body></html>"
)

DOCS_ALIAS = (
    "<!doctype html><html lang=en-us><head><title>https://example.org/docs/install/</title>"
    '<meta http-equiv=refresh content="0; url=https://example.org/docs/install/"></head></html>'
)

LLMS = "# Example\n\n## Docs\n\n- [Install](https://example.org/docs/install/)\n"

REDIRECTS = "# Netlify redirects\n/posts/id/ /posts/two--id/ 301!\n/posts/* /.netlify/functions/purl-resolver 200\n"


def write_site(site: Path) -> None:
    """Write a small built site to `site`."""
    files = {
        "index.html": HOME,
        "posts/two--id/index.html": POST,
        "posts/two/index.html": ALIAS,
        "tags/index.html": TAGS,
        "purls.json": PURLS,
        "_redirects": REDIRECTS,
        "css/site.css": "body{}",
    }
    for name, content in files.items():
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def write_docs_site(site: Path) -> None:
    """Write a small built site with the docs switch on: write_site, a docs page, its alias and llms.txt."""
    write_site(site)
    files = {
        "docs/install/index.html": DOCS_PAGE,
        "docs/setup/index.html": DOCS_ALIAS,
        "llms.txt": LLMS,
    }
    for name, content in files.items():
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def write_template(template: Path, hugo_version: str = "0.136.5") -> None:
    """Write a minimal site source with netlify.toml and package.json."""
    template.mkdir(parents=True, exist_ok=True)
    (template / "netlify.toml").write_text(
        f'[build]\n  command = "hugo"\n\n[build.environment]\n  HUGO_VERSION = "{hugo_version}"\n'
    )
    (template / "package.json").write_text(
        '{"scripts": {"test": "tsx --test scripts/missing.test.ts",'
        ' "ids": "tsx scripts/ids.ts", "build": "hugo --gc --minify"}}'
    )
    (template / "scripts").mkdir(exist_ok=True)
    (template / "scripts" / "ids.ts").write_text("export {};\n")
    (template / "content.md").write_text("# content\n")


FAKE_HUGO = '''\
#!/usr/bin/env python3
"""Fake Hugo: prints $FAKE_HUGO_VERSION, or copies $FAKE_HUGO_SITE to --destination.

With the docs switch on in $HUGO_PARAMS_DOCS_ENABLE, it copies $FAKE_HUGO_DOCS_SITE when that is set.
"""
import json, os, shutil, sys
from pathlib import Path

args = sys.argv[1:]
if args == ["version"]:
    print(os.environ["FAKE_HUGO_VERSION"])
    sys.exit(0)
docs = os.environ.get("HUGO_PARAMS_DOCS_ENABLE")
Path(os.environ["FAKE_HUGO_LOG"]).write_text(json.dumps({"args": args, "cwd": os.getcwd(), "docs": docs,
    "files": sorted(str(p.relative_to(os.getcwd())) for p in Path.cwd().rglob("*") if p.is_file())}))
if os.environ.get("FAKE_HUGO_FAIL"):
    print("Error: template broke", file=sys.stderr)
    sys.exit(1)
dest = args[args.index("--destination") + 1]
site = os.environ["FAKE_HUGO_SITE"]
if docs == "true" and os.environ.get("FAKE_HUGO_DOCS_SITE"):
    site = os.environ["FAKE_HUGO_DOCS_SITE"]
shutil.copytree(site, dest)
'''

FAKE_NPM = '''\
#!/usr/bin/env python3
"""Fake npm: logs its arguments and directory to $FAKE_NPM_LOG, and writes node_modules/.installed."""
import json, os, sys
from pathlib import Path

Path(os.environ["FAKE_NPM_LOG"]).write_text(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd()}))
if os.environ.get("FAKE_NPM_FAIL"):
    print("npm error: lockfile out of sync", file=sys.stderr)
    sys.exit(1)
Path("node_modules").mkdir(exist_ok=True)
Path("node_modules/.installed").write_text("")
'''

PINNED = "hugo v0.136.5-46cccb021bc6425455f4eec093f5cc4a32f1d12c+extended linux/amd64 BuildDate=2024-10-24T12:26:27Z VendorInfo=gohugoio"


def fake_hugo(tmp: Path, site: Path, version: str = PINNED) -> str:
    """Install a fake Hugo in `tmp` that builds `site`; return its path.

    The fake reads its settings from the environment, which this sets.
    """
    hugo = tmp / "hugo"
    hugo.write_text(FAKE_HUGO)
    hugo.chmod(0o755)
    os.environ["FAKE_HUGO_VERSION"] = version
    os.environ["FAKE_HUGO_SITE"] = str(site)
    os.environ["FAKE_HUGO_LOG"] = str(tmp / "hugo-log.json")
    os.environ.pop("FAKE_HUGO_FAIL", None)
    os.environ.pop("FAKE_HUGO_DOCS_SITE", None)
    os.environ.pop("HUGO_PARAMS_DOCS_ENABLE", None)
    return str(hugo)


FAKE_COPIER = f"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
sys.path.insert(0, {str(HERE)!r})
import support
if os.environ.get("FAKE_COPIER_FAIL"):
    print("copier says no")
    sys.exit(2)
args = sys.argv[1:]
stage, dest = Path(args[-2]), Path(args[-1])
data_file = Path(args[args.index("--data-file") + 1])
staged = sorted(path.relative_to(stage).as_posix() for path in stage.rglob("*") if path.is_file())
log = {{"args": args, "answers": json.loads(data_file.read_text()), "staged": staged}}
Path(os.environ["FAKE_COPIER_LOG"]).write_text(json.dumps(log))
support.write_template(dest)
"""


def fake_copier(tmp: Path) -> str:
    """Install a fake Copier in `tmp`; return its path.

    The fake logs its arguments, the answers of its data file and the staged files to `tmp`/copier-log.json,
    writes the minimal site of write_template as the stamp, and fails while $FAKE_COPIER_FAIL is set.
    """
    copier = tmp / "copier"
    copier.write_text(FAKE_COPIER)
    copier.chmod(0o755)
    os.environ["FAKE_COPIER_LOG"] = str(tmp / "copier-log.json")
    return str(copier)


def fake_npm(tmp: Path) -> str:
    """Install a fake npm in `tmp`; return its path.

    The fake logs to `tmp`/npm-log.json and fails while $FAKE_NPM_FAIL is set.
    """
    npm = tmp / "npm"
    npm.write_text(FAKE_NPM)
    npm.chmod(0o755)
    os.environ["FAKE_NPM_LOG"] = str(tmp / "npm-log.json")
    os.environ.pop("FAKE_NPM_FAIL", None)
    return str(npm)

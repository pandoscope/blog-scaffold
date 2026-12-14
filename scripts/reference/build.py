"""Build template/ with the pinned Hugo version."""

import os
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

# DECISION:SCOPE — The production build command of netlify.toml without its `-b $URL`,
# so URLs keep the baseURL of the site's config. Alternative: an unminified build,
# easier to read but not what the site ships.
BUILD_FLAGS = ["--gc", "--minify"]


class HugoError(Exception):
    """Hugo or npm is missing, Hugo is not the pinned version, or the build failed."""


def pinned_hugo_version(template_dir: Path) -> str:
    """Return the Hugo version the site pins.

    Params:
        template_dir: the site's root, holding netlify.toml.
    Returns:
        The HUGO_VERSION of netlify.toml's [build.environment], e.g. "0.136.5".
    Errors:
        HugoError when netlify.toml or HUGO_VERSION is missing.
    """
    netlify = template_dir / "netlify.toml"
    if not netlify.is_file():
        raise HugoError(f"No netlify.toml in template_dir={template_dir}: it pins the Hugo version")
    config = tomllib.loads(netlify.read_text())
    version = config.get("build", {}).get("environment", {}).get("HUGO_VERSION")
    if not version:
        raise HugoError(f"{netlify} has no [build.environment] HUGO_VERSION")
    return version


def find_hugo(explicit: str | None) -> str:
    """Return the Hugo binary to run.

    Params:
        explicit: a path given on the command line, or None.
    Returns:
        `explicit`, else $HUGO, else the `hugo` found on PATH.
    Errors:
        HugoError when none of them names an executable.
    """
    candidate = explicit or os.environ.get("HUGO") or "hugo"
    found = shutil.which(candidate)
    if found is None:
        raise HugoError(
            f"Hugo not found: hugo={candidate!r} (from --hugo, $HUGO or PATH). "
            "Install the pinned version with scripts/reference/install-hugo.sh"
        )
    return found


def find_npm(explicit: str | None) -> str:
    """Return the npm binary that installs the site's packages.

    Params:
        explicit: a path given on the command line, or None.
    Returns:
        `explicit`, else $NPM, else the `npm` found on PATH.
    Errors:
        HugoError when none of them names an executable.
    """
    candidate = explicit or os.environ.get("NPM") or "npm"
    found = shutil.which(candidate)
    if found is None:
        raise HugoError(
            f"npm not found: npm={candidate!r} (from --npm, $NPM or PATH). "
            "modules/blox builds its CSS with the Tailwind CLI that template/package.json lists; install Node.js"
        )
    return found


def install_packages(work_dir: Path, npm: str) -> None:
    """Install the npm packages of `work_dir`'s package-lock.json into its node_modules/.

    Hugo Blox builds its CSS with the Tailwind CLI, which package.json lists.

    Params:
        work_dir: the copy of the site that Hugo builds.
        npm: the npm binary, from find_npm.
    Errors:
        HugoError with npm's output when `npm ci` exits non-zero.
    """
    command = [npm, "ci", "--no-audit", "--no-fund"]
    result = subprocess.run(command, cwd=work_dir, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise HugoError(
            f"npm install failed in work_dir={work_dir}: command={command} exit={result.returncode}\n"
            f"{result.stdout}{result.stderr}"
        )


def check_hugo(hugo: str, version: str) -> None:
    """Require `hugo` to be the extended edition of `version`.

    Errors:
        HugoError naming the version found when it is another version,
        or not the extended edition.
    """
    found = subprocess.run([hugo, "version"], capture_output=True, text=True, check=True).stdout.strip()
    if not found.startswith(f"hugo v{version}-"):
        raise HugoError(f"{hugo} is not the pinned Hugo v{version}: it reports {found!r}")
    # DECISION:SCOPE — The extended edition is part of the pin: the reference is recorded with it,
    # and the standard edition lacks features a theme may call (SCSS, WebP encoding).
    if "+extended" not in found:
        raise HugoError(f"{hugo} is not the extended edition of Hugo v{version}: it reports {found!r}")


def _copy_unignored(template_dir: Path, work_dir: Path) -> None:
    """Copy the files of `template_dir` that git does not ignore to `work_dir`."""
    listed = subprocess.run(
        ["git", "-C", str(template_dir), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    for name in filter(None, listed.split("\0")):
        source = template_dir / name
        if not source.is_file():
            continue
        target = work_dir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def build_site(template_dir: Path, hugo: str, out_dir: Path, npm: str, env: dict[str, str] | None = None) -> None:
    """Build a copy of `template_dir` into `out_dir` with the production flags.

    Params:
        template_dir: the site's root; files git ignores are not copied.
        hugo: the Hugo binary, already checked by check_hugo.
        out_dir: the destination, created by Hugo.
        npm: the npm binary that installs the copy's packages before Hugo runs.
        env: variables set for Hugo on top of this process's environment, e.g. a site parameter.
    Errors:
        HugoError with npm's output when the install fails,
        or with Hugo's output when the build exits non-zero.
    """
    # A copy keeps Hugo's caches (resources/, go.sum) out of the checkout,
    # and stale ones out of the build.
    with tempfile.TemporaryDirectory() as work:
        _copy_unignored(template_dir, Path(work))
        install_packages(Path(work), npm)
        command = [hugo, *BUILD_FLAGS, "--destination", str(out_dir)]
        # Without stdin, an npm prompt that Hugo's Tailwind call raises fails instead of hanging.
        result = subprocess.run(
            command,
            cwd=work,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            env={**os.environ, **(env or {})},
        )
    if result.returncode != 0:
        raise HugoError(
            f"Hugo build failed: command={command} env={env} exit={result.returncode}\n{result.stdout}{result.stderr}"
        )

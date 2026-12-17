#!/usr/bin/env bash
# Install the extended edition of the Hugo version template/netlify.toml pins.
#
# Usage: scripts/reference/install-hugo.sh <dir>
# Puts the `hugo` binary in <dir> with the installer that every stamp carries,
# template/scripts/install-hugo.sh, which checks the archive against the
# release's checksums. Linux amd64 only, which is what CI runs.
set -euo pipefail

dest="${1:?usage: install-hugo.sh <dir>}"
here="$(cd "$(dirname "$0")" && pwd)"
version="$(python3 "$here/record.py" --pinned-hugo-version)"
exec bash "$here/../../template/scripts/install-hugo.sh" "$version" "$dest"

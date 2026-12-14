#!/usr/bin/env bash
# Install the extended edition of the Hugo version template/netlify.toml pins.
#
# Usage: scripts/reference/install-hugo.sh <dir>
# Puts the `hugo` binary in <dir>, after checking the archive against the
# release's checksums. Linux amd64 only, which is what CI runs.
set -euo pipefail

dest="${1:?usage: install-hugo.sh <dir>}"
here="$(cd "$(dirname "$0")" && pwd)"
version="$(python3 "$here/record.py" --pinned-hugo-version)"
archive="hugo_extended_${version}_linux-amd64.tar.gz"
release="https://github.com/gohugoio/hugo/releases/download/v${version}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
curl -sSfL -o "$work/$archive" "$release/$archive"
curl -sSfL -o "$work/checksums.txt" "$release/hugo_${version}_checksums.txt"
(cd "$work" && grep " ${archive}\$" checksums.txt | sha256sum -c -)

mkdir -p "$dest"
tar -xzf "$work/$archive" -C "$dest" hugo
"$dest/hugo" version

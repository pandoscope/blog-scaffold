#!/usr/bin/env bash
# Install the extended edition of Hugo <version> into <dir>, after checking the archive against the release's checksums.
# The CI workflow, .github/workflows/blog-ci.yml, installs the version that netlify.toml pins with it.
#
# Usage: scripts/install-hugo.sh <version> <dir>
# Linux amd64 only, which GitHub's hosted runners are; it fails on any other machine.
set -euo pipefail

version="${1:?usage: install-hugo.sh <version> <dir>}"
dest="${2:?usage: install-hugo.sh <version> <dir>}"
machine="$(uname -s)-$(uname -m)"
if [ "$machine" != "Linux-x86_64" ]; then
  echo "install-hugo.sh installs Hugo for Linux-x86_64 only, not for machine=$machine" >&2
  exit 1
fi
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

#!/usr/bin/env bash
# Install the extended edition of Hugo <version> into <dir>, after checking the archive against the release's checksums.
# The CI workflow, .github/workflows/blog-ci.yml, installs the version that netlify.toml pins with it.
#
# Usage: scripts/install-hugo.sh <version> <dir>
# Linux x86_64 and Linux arm64 (aarch64), the machines of GitHub's hosted runners and of most self-hosted ones;
# it fails on any other machine.
set -euo pipefail

version="${1:?usage: install-hugo.sh <version> <dir>}"
dest="${2:?usage: install-hugo.sh <version> <dir>}"
machine="$(uname -s)-$(uname -m)"
case "$machine" in
  Linux-x86_64) platform="linux-amd64" ;;
  Linux-aarch64 | Linux-arm64) platform="linux-arm64" ;;
  *)
    echo "install-hugo.sh installs Hugo for Linux-x86_64 and Linux-aarch64 only, not for machine=$machine" >&2
    exit 1
    ;;
esac
archive="hugo_extended_${version}_${platform}.tar.gz"
release="https://github.com/gohugoio/hugo/releases/download/v${version}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
curl -sSfL -o "$work/$archive" "$release/$archive"
curl -sSfL -o "$work/checksums.txt" "$release/hugo_${version}_checksums.txt"
(cd "$work" && grep " ${archive}\$" checksums.txt | sha256sum -c -)

mkdir -p "$dest"
tar -xzf "$work/$archive" -C "$dest" hugo
"$dest/hugo" version

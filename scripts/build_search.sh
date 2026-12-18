#!/bin/sh
# Builds the ladder's own search and installs it as tools/bin/ladder-search-<version>.
#
# The binary is stamped with the commit it was built from, and reports it in its
# UCI name, so a rated run can be tied to the code that played it. The version
# comes from search/Cargo.toml. A rung names a version, so raise the version
# whenever a change makes the search play differently.
#
# Usage: scripts/build_search.sh          (build the code as it is now)
#        scripts/build_search.sh <ref>    (build the code as it was at a tag or commit)
set -eu
cd "$(git rev-parse --show-toplevel)"
BIN="$PWD/tools/bin"
mkdir -p "$BIN"

if [ $# -ge 1 ]; then
  commit=$(git rev-parse --short=12 "$1^{commit}")
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  git archive "$commit" search | tar -x -C "$work"
  source="$work/search"
else
  commit=$(git rev-parse --short=12 HEAD)
  # Uncommitted changes to the search make the stamp say so.
  if [ -n "$(git status --porcelain -- search)" ]; then commit="$commit-dirty"; fi
  source="$PWD/search"
fi

version=$(sed -n 's/^version = "\(.*\)"$/\1/p' "$source/Cargo.toml" | head -1)
LADDER_COMMIT="$commit" cargo build --release --quiet --locked \
  --manifest-path "$source/Cargo.toml" --target-dir "$PWD/search/target"
install -m 755 "$PWD/search/target/release/ladder-search" "$BIN/ladder-search-$version"
echo "installed tools/bin/ladder-search-$version, built from $commit"

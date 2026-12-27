#!/bin/bash
# Pravi katalog od svega objavljenog.
set -e
mkdir -p info
for id in $(python3 scripts/zemlje.py matrix | jq -r '.[].id'); do
  gh release download "zemlja-$id" -R "$GITHUB_REPOSITORY" -p "$id.json" -D info 2>/dev/null || true
done
ls info
python3 scripts/zemlje.py catalog "https://github.com/$GITHUB_REPOSITORY/releases/download/" info/*.json > katalog.json
gh release view katalog -R "$GITHUB_REPOSITORY" >/dev/null 2>&1 || \
  gh release create katalog -R "$GITHUB_REPOSITORY" --title "Katalog" --notes "Spisak zemalja za aplikaciju."
gh release upload katalog katalog.json -R "$GITHUB_REPOSITORY" --clobber

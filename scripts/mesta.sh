#!/bin/bash
# Mesta jedne zemlje: mesta.sh <geofabrik putanja> -> <ime>.tsv.gz
set -euo pipefail
name=$(echo "$1" | tr / -)
curl -sSfL --connect-timeout 20 --retry 25 --retry-all-errors --retry-delay 90 -o a.osm.pbf "https://download.geofabrik.de/europe/$1-latest.osm.pbf"
osmium tags-filter a.osm.pbf $(python3 scripts/mesta.py filteri) -o b.osm.pbf --overwrite
python3 scripts/mesta.py izvuci b.osm.pbf "$name.tsv"
gzip -9f "$name.tsv"
rm a.osm.pbf b.osm.pbf

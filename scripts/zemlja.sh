#!/bin/bash
# Pravi kartu, rute i pretragu jedne zemlje i objavljuje ih u release "zemlja-<id>".
# Upotreba: zemlja.sh <id> "<naziv>" "<geofabrik putanje>"
set -uo pipefail
id="$1"; name="$2"; paths="$3"
root="$(pwd)"; mkdir -p rad out; cd rad

get() { curl -sSfL --retry 8 --retry-all-errors --retry-delay 45 -o "$1" "$2"; }

pbfs=(); polys=()
for p in $paths; do
  get "$p.osm.pbf" "https://download.geofabrik.de/europe/$p-latest.osm.pbf" || exit 1
  get "$p.poly" "https://download.geofabrik.de/europe/$p.poly" || exit 1
  pbfs+=("$p.osm.pbf"); polys+=("$p.poly")
done
if [ "${#pbfs[@]}" -gt 1 ]; then
  osmium merge "${pbfs[@]}" -o sve.osm.pbf && rm "${pbfs[@]}" || exit 1
else
  mv "${pbfs[0]}" sve.osm.pbf
fi

info="{}"
stamp=$(date -u +%Y%m%d%H)
# Fajl veći od 1,9 GB se deli, jer je toliko najviše po fajlu u izdanju.
add() {
  local kind="$1" file="$2" size
  size=$(stat -c %s "$file")
  # Ime nosi datum, da se skidanje u toku ne pomeša sa novom verzijom.
  dated="${file%%.*}-$stamp.${file#*.}"; mv "$file" "$dated"; file="$dated"
  hash=$(sha256sum "$file" | cut -c1-16)
  "$root/delovi/delovi" "$file" > "$root/out/$file.delovi" || return 1
  if [ "$size" -gt 1900000000 ]; then
    split -b 1900000000 -d "$file" "$file." && rm "$file"
    mv "$file".[0-9]* "$root/out/"
  else
    mv "$file" "$root/out/"
  fi
  parts=$(cd "$root/out" && ls "$file"* | grep -v delovi | jq -R . | jq -sc .)
  info=$(echo "$info" | jq -c --arg k "$kind" --argjson p "$parts" --argjson s "$size" --arg h "$hash" --arg d "$file.delovi" '.[$k]={parts:$p,size:$s,id:$h,pieces:$d,cut:1900000000}')
}

echo "::group::karta"
zoom=15
[ "$(stat -c %s sve.osm.pbf)" -gt 1500000000 ] && zoom=14
python3 "$root/scripts/zemlje.py" region obris.geojson "${polys[@]}"
for i in $(seq 0 10); do
  url="https://build.protomaps.com/$(date -u -d "$i days ago" +%Y%m%d).pmtiles"
  curl -sfI "$url" >/dev/null && break
done
if "$root/pmtiles" extract "$url" karta.pmtiles --region=obris.geojson --maxzoom=$zoom && "$root/pmtiles" verify karta.pmtiles; then
  add map karta.pmtiles
fi
echo "::endgroup::"

echo "::group::pretraga"
if python3 "$root/scripts/pretraga.py" sve.osm.pbf pretraga.db && gzip -9 pretraga.db; then
  add search pretraga.db.gz
fi
echo "::endgroup::"

echo "::group::rute"
if docker run --rm -v "$PWD:/data" -w /data ghcr.io/valhalla/valhalla:3.9.2 bash -c '
    set -e
    valhalla_build_config --mjolnir-tile-dir /data/tiles --mjolnir-tile-extract /data/rute.tar \
      --mjolnir-admin /data/admins.sqlite --mjolnir-timezone /data/tz.sqlite > valhalla.json
    valhalla_build_admins -c valhalla.json sve.osm.pbf
    valhalla_build_tiles -c valhalla.json sve.osm.pbf
    valhalla_build_extract -c valhalla.json
  '; then
  sudo chown -R "$(id -u)" .
  add routes rute.tar
fi
echo "::endgroup::"

echo "$info" > "$root/out/$id.json"
echo "$info"
[ "$info" != "{}" ] || exit 1
tag="zemlja-$id"
gh release view "$tag" -R "$GITHUB_REPOSITORY" >/dev/null 2>&1 || \
  gh release create "$tag" -R "$GITHUB_REPOSITORY" --title "$name" --notes "OpenStreetMap podaci (ODbL), Protomaps."
echo "{}" > pre.json
gh release download "$tag" -R "$GITHUB_REPOSITORY" -p "$id.json" -O pre.json --clobber 2>/dev/null || echo "{}" > pre.json
# Spisak ide poslednji, kad su svi fajlovi već tu.
ls "$root"/out/* | grep -v "\.json$" | xargs -d '\n' gh release upload "$tag" -R "$GITHUB_REPOSITORY" --clobber || exit 1
# Vrsta koja sada nije uspela zadržava prethodnu verziju.
jq -c -s '.[0] * .[1]' pre.json "$root/out/$id.json" > spoj.json && mv spoj.json "$root/out/$id.json"
gh release upload "$tag" "$root/out/$id.json" -R "$GITHUB_REPOSITORY" --clobber || exit 1
assets=$(gh release view "$tag" -R "$GITHUB_REPOSITORY" --json assets -q '.assets[].name')
python3 "$root/scripts/zemlje.py" stale "$assets" pre.json "$root/out/$id.json" | while read -r old; do
  [ -z "$old" ] || gh release delete-asset "$tag" "$old" -R "$GITHUB_REPOSITORY" -y
done
# Nepotpuna zemlja se vidi kao neuspeh, ali ono što je napravljeno ostaje objavljeno.
[ "$(echo "$info" | jq 'length')" = 3 ]

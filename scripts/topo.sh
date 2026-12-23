#!/bin/bash
# Pravi izohipse i reljef jedne zemlje i objavljuje ih u release "topo-<id>".
# Upotreba: topo.sh <id> "<naziv>" "<geofabrik putanje>"
set -euo pipefail
id="$1"; name="$2"; paths="$3"
root="$(pwd)"; mkdir -p rad out; cd rad

tag="topo-$id"
# Već napravljena zemlja se preskače, pa ponovno pokretanje radi samo ono što je ostalo.
if gh release download "$tag" -R "$GITHUB_REPOSITORY" -p "$id.json" -O - >/dev/null 2>&1; then
  echo "$name je već napravljena"; exit 0
fi
# Obrise skida jednom prvi posao, jer izvor zna da odbije deo mašina.
polys=()
for p in $paths; do
  polys+=("$root/obrisi/$p.poly")
done
python3 "$root/scripts/topo.py" region obris.geojson "${polys[@]}"

# Jedno po jedno polje, da memorija i disk ostanu mali.
contours() {
  for cell in $(python3 "$root/scripts/topo.py" cells obris.geojson); do
    file="${cell#*/}.hgt"
    code=$(curl -sSL --retry 5 --retry-all-errors -o "$file.gz" -w '%{http_code}' \
      "https://s3.amazonaws.com/elevation-tiles-prod/skadi/$cell.hgt.gz")
    # Polja na otvorenom moru ne postoje.
    if [ "$code" != 200 ]; then rm -f "$file.gz"; echo "nema $cell ($code)" >&2; continue; fi
    gunzip -f "$file.gz"
    # Pola rezolucije (oko 60 m): glađe linije i mnogo manji fajl.
    # Alati umeju da pišu na standardni izlaz, a on ovde ide u tippecanoe.
    gdal_translate -q -outsize 50% 50% -r average "$file" polje.tif >&2
    gdal_contour -q -a ele -i 20 -f GeoJSONSeq polje.tif polje.geojsonl >&2
    python3 "$root/scripts/topo.py" contours < polje.geojsonl
    rm -f "$file" polje.tif polje.geojsonl
  done
}
contours | tippecanoe -q -o contours.pmtiles -l contours -Z10 -z13 --drop-densest-as-needed --simplification=6
python3 "$root/scripts/topo.py" relief obris.geojson relief.pmtiles

info="{}"
# Fajl veći od 1,9 GB se deli, jer je toliko najviše po fajlu u izdanju.
for kind in contours relief; do
  file="$kind.pmtiles"
  size=$(stat -c %s "$file")
  if [ "$size" -gt 1900000000 ]; then
    split -b 1900000000 -d "$file" "$file." && rm "$file"
    mv "$file".[0-9]* "$root/out/"
  else
    mv "$file" "$root/out/"
  fi
  parts=$(cd "$root/out" && ls "$file"* | jq -R . | jq -sc .)
  info=$(echo "$info" | jq -c --arg k "$kind" --argjson p "$parts" --argjson s "$size" '.[$k]={parts:$p,size:$s}')
done
echo "$info" > "$root/out/$id.json"
echo "$info"
gh release view "$tag" -R "$GITHUB_REPOSITORY" >/dev/null 2>&1 || \
  gh release create "$tag" -R "$GITHUB_REPOSITORY" --title "$name - visine" --notes "Visine: Mapzen Terrain Tiles (SRTM, EU-DEM i drugi)."
gh release upload "$tag" "$root"/out/* -R "$GITHUB_REPOSITORY" --clobber

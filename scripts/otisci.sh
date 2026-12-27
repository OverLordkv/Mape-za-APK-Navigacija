#!/bin/bash
# Za svaku objavljenu zemlju pravi otiske fajlova koji ih još nemaju.
set -uo pipefail
R="$GITHUB_REPOSITORY"; root="$(pwd)"; mkdir -p otisci; cd otisci
bad=0
for id in $(python3 "$root/scripts/zemlje.py" matrix | jq -r '.[].id'); do
  rm -rf ./*; tag="zemlja-$id"
  gh release download "$tag" -R "$R" -p "$id.json" 2>/dev/null || { echo "$id: nije objavljeno"; continue; }
  for kind in $(jq -r 'to_entries[] | select(.value.id == null) | .key' "$id.json"); do
    ok=1; : > ceo; name=""
    for part in $(jq -r --arg k "$kind" '.[$k].parts[]' "$id.json"); do
      name="${name:-${part%.00}}"
      gh release download "$tag" -R "$R" -p "$part" && cat "$part" >> ceo && rm "$part" || { ok=0; break; }
    done
    if [ $ok = 1 ] && [ "$(stat -c %s ceo)" = "$(jq -r --arg k "$kind" '.[$k].size' "$id.json")" ] && "$root/delovi/delovi" ceo > "$name.delovi" &&
       gh release upload "$tag" "$name.delovi" -R "$R" --clobber; then
      jq -c --arg k "$kind" --arg h "$(sha256sum ceo | cut -c1-16)" --arg d "$name.delovi" '.[$k] += {id:$h,pieces:$d,cut:1900000000}' "$id.json" > n && mv n "$id.json"
      echo "$id $kind: $(stat -c %s ceo) bajtova, spisak $(stat -c %s "$name.delovi")"
    else
      echo "$id $kind: NIJE USPELO"; bad=1
    fi
    rm -f ceo ./*.delovi
  done
  gh release upload "$tag" "$id.json" -R "$R" --clobber || bad=1
done
exit $bad

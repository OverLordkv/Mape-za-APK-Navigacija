"""Visinski podaci za topografsku kartu: izohipse i senčenje reljefa.
  python3 topo.py region izlaz.geojson a.poly …
  python3 topo.py cells region.geojson            polja od jednog stepena
  python3 topo.py contours < in.geojsonl > out    priprema izohipsi za tippecanoe
  python3 topo.py relief region.geojson out.pmtiles
  python3 topo.py catalog BASE info/*
"""
import json, math, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

from shapely.geometry import box, shape
from shapely.prepared import prep

import zemlje

TERRARIUM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{}/{}/{}.png"
RELIEF_ZOOMS = range(5, 13)
KINDS = ("contours", "relief")


def _cells(region):
    area = prep(shape(region))
    west, south, east, north = shape(region).bounds
    for lat in range(math.floor(south), math.ceil(north)):
        for lon in range(math.floor(west), math.ceil(east)):
            if area.intersects(box(lon, lat, lon + 1, lat + 1)):
                yield lat, lon


def hgt_names(region):
    names = []
    for lat, lon in _cells(region):
        row = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}"
        names.append(f"{row}/{row}{'E' if lon >= 0 else 'W'}{abs(lon):03d}")
    return names


def _lat(y, n):
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))


def _row(lat, n):
    return int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def relief_tiles(region, z):
    geometry = shape(region)
    area = prep(geometry)
    west, south, east, north = geometry.bounds
    n = 2 ** z
    tiles = []
    for x in range(int((west + 180) / 360 * n), min(int((east + 180) / 360 * n), n - 1) + 1):
        left = x / n * 360 - 180
        for y in range(_row(north, n), min(_row(south, n), n - 1) + 1):
            if area.intersects(box(left, _lat(y + 1, n), left + 360 / n, _lat(y, n))):
                tiles.append((z, x, y))
    return tiles


def contour_feature(line):
    """Jedna izohipsa: glavna je na 100 m i vidi se ranije. Nivo mora se preskače."""
    feature = json.loads(line.strip("\x1e \n"))
    ele = int(round(feature["properties"]["ele"]))
    if ele <= 0:
        return None
    index = 1 if ele % 100 == 0 else 0
    feature["properties"] = {"ele": ele, "idx": index}
    feature["tippecanoe"] = {"minzoom": 10 if index else 12}
    return json.dumps(feature, separators=(",", ":"))


def write_relief(path, tiles, region):
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer

    west, south, east, north = shape(region).bounds
    zooms = [z for z, _, _ in tiles]
    with open(path, "wb") as f:
        writer = Writer(f)
        for key in sorted(tiles, key=lambda k: zxy_to_tileid(*k)):
            writer.write_tile(zxy_to_tileid(*key), tiles[key])
        header = {
            "tile_type": TileType.PNG, "tile_compression": Compression.NONE,
            "min_zoom": min(zooms), "max_zoom": max(zooms),
            "min_lon_e7": int(west * 1e7), "min_lat_e7": int(south * 1e7),
            "max_lon_e7": int(east * 1e7), "max_lat_e7": int(north * 1e7),
            "center_zoom": min(zooms),
            "center_lon_e7": int((west + east) / 2 * 1e7), "center_lat_e7": int((south + north) / 2 * 1e7),
        }
        writer.finalize(header, {"attribution": "Mapzen Terrain Tiles (SRTM, EU-DEM i drugi)", "encoding": "terrarium"})


def _fetch(key):
    for attempt in range(6):
        try:
            with urllib.request.urlopen(TERRARIUM.format(*key), timeout=30) as response:
                return key, response.read()
        except urllib.error.HTTPError as error:
            if error.code in (403, 404):
                return key, None
        except OSError:
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError(f"pločica {key} se ne skida")


def relief(region, path):
    keys = [key for z in RELIEF_ZOOMS for key in relief_tiles(region, z)]
    print(f"pločica: {len(keys)}", file=sys.stderr)
    with ThreadPoolExecutor(32) as pool:
        tiles = {key: data for key, data in pool.map(_fetch, keys) if data}
    write_relief(path, tiles, region)


def catalog(infos, base):
    countries = []
    for c in zemlje.COUNTRIES:
        info = infos.get(c["id"])
        if not info or any(kind not in info for kind in KINDS):
            continue
        files = {kind: {"size": info[kind]["size"], "parts": [f"{base}topo-{c['id']}/{p}" for p in info[kind]["parts"]]}
                 for kind in KINDS}
        countries.append({"id": c["id"], "name": c["name"], "group": c["group"], "files": files})
    return {"countries": countries}


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    if command == "region":
        with open(args[0], "w") as out:
            json.dump(zemlje.region([open(p).read() for p in args[1:]]), out)
    elif command == "cells":
        print("\n".join(hgt_names(json.load(open(args[0])))))
    elif command == "contours":
        for line in sys.stdin:
            result = contour_feature(line)
            if result:
                print(result)
    elif command == "relief":
        relief(json.load(open(args[0])), args[1])
    elif command == "catalog":
        infos = {os.path.basename(p)[:-5]: json.load(open(p)) for p in args[1:]}
        print(json.dumps(catalog(infos, args[0]), ensure_ascii=False))

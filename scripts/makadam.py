"""OSM izvod -> GeoJSON linije neasfaltiranih puteva sa ocenom težine (za tippecanoe).
Upotreba: python3 makadam.py izvod1.osm.pbf [izvod2.osm.pbf …] > putevi.geojsonl

g: 1–5 kao tracktype (1 utvrđen, 5 veoma grub), 6 skoro neprohodno, 0 bez podataka.
"""
import json, sys

ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "road", "track"}
PAVED = ("asphalt", "paved", "concrete", "paving_stones", "sett", "cobblestone", "unhewn_cobblestone", "metal", "wood", "chipseal", "bricks")
SURFACE = {
    "compacted": 1, "fine_gravel": 1,
    "gravel": 2, "pebblestone": 2,
    "unpaved": 3, "dirt": 3, "ground": 3, "earth": 3, "soil": 3, "stone": 3,
    "grass": 4, "sand": 4, "clay": 4, "woodchips": 4,
    "mud": 5, "rock": 5,
}
SMOOTH = {"very_bad": 4, "horrible": 5, "very_horrible": 6, "impassable": 6}


def grade(tags):
    """Ocena 0–6, ili None ako put nije makadam."""
    highway = tags.get("highway")
    if highway not in ROADS:
        return None
    surface = tags.get("surface", "").split(";")[0].strip()
    if surface.startswith(PAVED):
        return None
    kind = tags.get("tracktype", "")
    known = int(kind[5]) if kind[:5] == "grade" and kind[5:] in ("1", "2", "3", "4", "5") else SURFACE.get(surface)
    if known is None and highway != "track":
        return None
    rough = SMOOTH.get(tags.get("smoothness"))
    if rough is not None:
        return max(rough, known or 0)
    return known or 0


def main(sources):
    import osmium
    done = set()
    for source in sources:
        for way in osmium.FileProcessor(source, osmium.osm.NODE | osmium.osm.WAY).with_locations():
            if not way.is_way() or way.id in done:
                continue
            g = grade({t.k: t.v for t in way.tags if t.k in ("highway", "surface", "tracktype", "smoothness")})
            if g is None:
                continue
            done.add(way.id)
            line = [[round(n.lon, 6), round(n.lat, 6)] for n in way.nodes if n.location.valid()]
            if len(line) > 1:
                print(json.dumps({
                    "type": "Feature", "properties": {"g": g}, "geometry": {"type": "LineString", "coordinates": line},
                }, separators=(",", ":")))


if __name__ == "__main__":
    main(sys.argv[1:])

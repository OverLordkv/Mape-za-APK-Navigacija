"""OSM izvod -> GeoJSON linije neasfaltiranih puteva sa ocenom težine (za tippecanoe).
Upotreba: python3 makadam.py izvod1.osm.pbf [izvod2.osm.pbf …] > putevi.geojsonl

k: r običan put, t track, p uska staza (samo gde motorna vozila nisu izričito zabranjena).
g: 1–5 kao tracktype (1 utvrđen, 5 veoma grub), 6 skoro neprohodno, 0 bez podataka.
"""
import json, sys

ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "road", "track"}
PATHS = {"path", "bridleway"}
MTB = {"0": 2, "1": 3, "2": 4, "3": 5}
PAVED = ("asphalt", "paved", "concrete", "paving_stones", "sett", "cobblestone", "unhewn_cobblestone", "metal", "wood", "chipseal", "bricks")
SURFACE = {
    "compacted": 1, "fine_gravel": 1,
    "gravel": 2, "pebblestone": 2,
    "unpaved": 3, "dirt": 3, "ground": 3, "earth": 3, "soil": 3, "stone": 3,
    "grass": 4, "sand": 4, "clay": 4, "woodchips": 4,
    "mud": 5, "rock": 5,
}
SMOOTH = {"very_bad": 4, "horrible": 5, "very_horrible": 6, "impassable": 6}


def motor_allowed(tags):
    """Najodređenija oznaka odlučuje; bez oznake se ne zna, pa se staza prikazuje."""
    for key in ("motorcycle", "motor_vehicle", "vehicle", "access"):
        if key in tags:
            return tags[key] not in ("no", "private", "forestry", "agricultural")
    # Obeležena samo za pešake ili bicikle, ili teža planinarska.
    if "designated" in (tags.get("foot"), tags.get("bicycle")):
        return False
    return tags.get("sac_scale", "hiking") == "hiking"


def kind(tags):
    """r, t, p ili None ako put ne ide na sloj."""
    highway = tags.get("highway")
    if highway in PATHS:
        return "p" if motor_allowed(tags) else None
    return "t" if highway == "track" else "r" if highway in ROADS else None


def grade(tags):
    """Ocena 0–6, ili None ako put nije makadam."""
    highway = tags.get("highway")
    path = highway in PATHS
    if highway not in ROADS and not path:
        return None
    surface = tags.get("surface", "").split(";")[0].strip()
    if surface.startswith(PAVED):
        return None
    track = tags.get("tracktype", "")
    known = int(track[5]) if track[:5] == "grade" and track[5:] in ("1", "2", "3", "4", "5") else SURFACE.get(surface)
    if path and "mtb:scale" in tags:
        known = max(known or 0, MTB.get(tags["mtb:scale"][:1], 6))
    if known is None and highway != "track" and not path:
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
            tags = {t.k: t.v for t in way.tags}
            k, g = kind(tags), grade(tags)
            if k is None or g is None:
                continue
            done.add(way.id)
            line = [[round(n.lon, 6), round(n.lat, 6)] for n in way.nodes if n.location.valid()]
            if len(line) > 1:
                print(json.dumps({
                    "type": "Feature", "properties": {"g": g, "k": k}, "geometry": {"type": "LineString", "coordinates": line},
                }, separators=(",", ":")))


if __name__ == "__main__":
    main(sys.argv[1:])

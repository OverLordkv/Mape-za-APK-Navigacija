"""OSM izvod -> mala SQLite baza zabrana za motocikle i zatvorenih puteva.
Upotreba: python3 zabrane.py izlaz.db izvod1.osm.pbf [izvod2.osm.pbf …]

kind: moto (stalna zabrana), closed (u izgradnji), season (po mesecima), time (po danima i satima).
cond: uslov iz OSM-a kad je zabranjeno; sa "!" na početku je uslov kad je DOZVOLJENO.
"""
import os, re, sqlite3, sys
import osmium
from pretraga import latin

ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential"}
ROADS |= {r + "_link" for r in ("motorway", "trunk", "primary", "secondary", "tertiary")}
KEYS = ("motorcycle", "motor_vehicle", "vehicle", "access")
# Uslovi po težini, dužini i slično ne važe za motocikl.
OTHER = re.compile(r"[<>=]|hgv|trailer|bus|weight|length|axle|height|width|disabled|resident|delivery", re.I)
MONTH = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|winter|summer|snow|ice)\b", re.I)


def conditions(text):
    """"no @ (A); yes @ (B)" -> [("no", "A"), ("yes", "B")]"""
    found = []
    for m in re.finditer(r"([a-z_]+)\s*@\s*(\((?:[^()]|\([^()]*\))*\)|[^;]+)", text):
        rule = m.group(2).strip()
        if rule.startswith("(") and rule.endswith(")"):
            rule = rule[1:-1].strip()
        found.append((m.group(1), rule))
    return found


def bans(tags):
    """(kind, cond) za jedan put, ili None."""
    highway = tags.get("highway")
    if highway == "construction":
        return ("closed", "") if tags.get("construction") in ROADS else None
    track = highway == "track"
    if highway not in ROADS and not track:
        return None
    # Za motocikl važi najodređenija oznaka koja postoji.
    base = next((tags.get(k) for k in KEYS[:2 if track else 4] if k in tags), None)
    rules = next((conditions(tags.get(k + ":conditional")) for k in KEYS if k + ":conditional" in tags), [])
    rules = [(v, c) for v, c in rules if not OTHER.search(c)]
    if base == "no":
        open_when = [c for v, c in rules if v != "no"]
        if open_when:
            cond = "!" + "; ".join(open_when)
            return ("season" if MONTH.search(cond) else "time", cond)
        return ("moto", "")
    closed_when = [c for v, c in rules if v == "no"]
    if closed_when:
        cond = "; ".join(closed_when)
        return ("season" if MONTH.search(cond) else "time", cond)
    if tags.get("seasonal") in ("yes", "summer"):
        return ("season", "")
    return None


def encode(points):
    """Isti zapis kao Valhalla: polyline sa 6 decimala."""
    out, last = [], [0, 0]
    for point in points:
        for i in (0, 1):
            value = round(point[i] * 1e6)
            delta, last[i] = value - last[i], value
            delta = ~(delta << 1) if delta < 0 else delta << 1
            while delta >= 0x20:
                out.append(chr((0x20 | (delta & 0x1F)) + 63))
                delta >>= 5
            out.append(chr(delta + 63))
    return "".join(out)


class Collect(osmium.SimpleHandler):
    def __init__(self, db):
        super().__init__()
        self.db = db

    def way(self, w):
        found = bans(w.tags)
        if not found:
            return
        points = [(round(n.lat, 6), round(n.lon, 6)) for n in w.nodes if n.location.valid()]
        if len(points) < 2:
            return
        lats, lons = [p[0] for p in points], [p[1] for p in points]
        name = w.tags.get("name:sr-Latn") or w.tags.get("name") or w.tags.get("ref") or ""
        self.db.execute(
            "INSERT INTO bans(kind,cond,name,south,west,north,east,shape) VALUES(?,?,?,?,?,?,?,?)",
            (*found, latin(name), min(lats), min(lons), max(lats), max(lons), encode(points)))


def build(sources, target):
    if os.path.exists(target):
        os.remove(target)
    db = sqlite3.connect(target)
    db.execute("CREATE TABLE bans(id INTEGER PRIMARY KEY, kind TEXT, cond TEXT, name TEXT,"
               " south REAL, west REAL, north REAL, east REAL, shape TEXT)")
    index = target + ".nodes"
    for source in sources:
        Collect(db).apply_file(source, locations=True, idx="sparse_file_array," + index)
        if os.path.exists(index):
            os.remove(index)
    db.execute("CREATE INDEX bans_south ON bans(south)")
    db.commit()
    db.execute("VACUUM")
    print(dict(db.execute("SELECT kind, count(*) FROM bans GROUP BY kind")))
    db.close()


if __name__ == "__main__":
    build(sys.argv[2:], sys.argv[1])

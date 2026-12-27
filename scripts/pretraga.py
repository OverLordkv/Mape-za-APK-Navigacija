"""OSM izvod -> SQLite baza za pretragu adresa, ulica, mesta i POI.
Upotreba: python3 pretraga.py srbija.osm.pbf pretraga.db
"""
import math, os, sqlite3, sys
import osmium

CYRILLIC = "абвгдђежзијклљмнњопрстћуфхцчџш"
LATIN = "a b v g d đ e ž z i j k l lj m n nj o p r s t ć u f h c č dž š".split(" ")
PLAIN = {"č": "c", "ć": "c", "š": "s", "ž": "z", "đ": "dj"}


def latin(text):
    out = []
    for c in text:
        i = CYRILLIC.find(c.lower())
        if i < 0:
            out.append(c)
        else:
            out.append(LATIN[i][0].upper() + LATIN[i][1:] if c.isupper() else LATIN[i])
    return "".join(out)


def search_key(text):
    """Isto kao searchKey u aplikaciji."""
    text = "".join(PLAIN.get(c, c) for c in latin(text).lower())
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


# (kategorija, naziv kad objekat nema ime, ključ, vrednosti)
POI = [
    ("fuel", "Pumpa", "amenity", {"fuel"}),
    ("moto", "Moto radnja", "shop", {"motorcycle", "motorcycle_repair"}),
    ("service", "Servis", "shop", {"car_repair", "tyres"}),
    ("food", "Restoran", "amenity", {"restaurant", "fast_food"}),
    ("cafe", "Kafić", "amenity", {"cafe"}),
    ("sleep", "Smeštaj", "tourism", {"hotel", "motel", "guest_house", "hostel"}),
    ("camp", "Kamp", "tourism", {"camp_site", "caravan_site"}),
    ("shop", "Prodavnica", "shop", {"supermarket", "convenience"}),
    ("money", "Bankomat", "amenity", {"bank", "atm"}),
    ("health", "Apoteka / bolnica", "amenity", {"pharmacy", "hospital", "clinic"}),
    ("parking", "Parking", "amenity", {"parking", "motorcycle_parking"}),
    ("water", "Voda za piće", "amenity", {"drinking_water"}),
    ("water", "Izvor", "natural", {"spring"}),
    ("sight", "Vidikovac", "tourism", {"viewpoint"}),
    ("sight", "Vodopad", "waterway", {"waterfall"}),
    ("sight", "Pećina", "natural", {"cave_entrance"}),
    ("sight", "Znamenitost", "tourism", {"attraction", "museum"}),
    ("sight", "Znamenitost", "historic", {"monastery", "monument", "castle", "fort", "ruins"}),
    ("police", "Policija", "amenity", {"police"}),
    ("camera", "Kamera", "highway", {"speed_camera"}),
]
ADDRESS, STREET, TOWN, PLACE_POI = 0, 1, 2, 3
CELL = 0.1


class Collect(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.towns = []
        self.addresses = []
        self.streets = []
        self.pois = []

    def add(self, tags, lat, lon):
        name = tags.get("name:sr-Latn") or tags.get("name")
        if tags.get("place") in ("city", "town", "village", "hamlet", "suburb") and name:
            self.towns.append((latin(name), tags.get("place"), lat, lon))
        number = tags.get("addr:housenumber")
        street = tags.get("addr:street") or tags.get("addr:place")
        if number and street:
            self.addresses.append((latin(street), latin(number), tags.get("addr:city"), lat, lon))
        for category, fallback, key, values in POI:
            if tags.get(key) in values:
                if key == "natural" and tags.get("drinking_water") == "no":
                    return
                if category == "parking" and tags.get("access") in ("private", "no"):
                    return
                title = name or tags.get("brand") or tags.get("operator") or fallback
                title = latin(title)
                if fallback in ("Vidikovac", "Vodopad", "Pećina") and fallback.lower()[:5] not in title.lower():
                    title = f"{fallback} {title}"
                self.pois.append((category, title, lat, lon))
                return

    def node(self, n):
        if len(n.tags):
            self.add(n.tags, n.location.lat, n.location.lon)

    def way(self, w):
        if not len(w.tags):
            return
        points = [(x.lat, x.lon) for x in w.nodes if x.location.valid()]
        if not points:
            return
        if "highway" in w.tags and "name" in w.tags:
            lat, lon = points[len(points) // 2]
            self.streets.append((latin(w.tags.get("name:sr-Latn") or w.tags["name"]), lat, lon))
        closed = points[:-1] if len(points) > 1 and points[0] == points[-1] else points
        self.add(w.tags, sum(p[0] for p in closed) / len(closed), sum(p[1] for p in closed) / len(closed))


class Nearest:
    """Najbliže naselje, preko mreže ćelija."""

    def __init__(self, towns):
        self.cells = {}
        for name, kind, lat, lon in towns:
            if kind != "suburb":
                self.cells.setdefault((int(lat / CELL), int(lon / CELL)), []).append((lat, lon, name))

    def __call__(self, lat, lon):
        y, x = int(lat / CELL), int(lon / CELL)
        scale = math.cos(math.radians(lat))
        for ring in (1, 3):
            found = [t for dy in range(-ring, ring + 1) for dx in range(-ring, ring + 1)
                     for t in self.cells.get((y + dy, x + dx), ())]
            if found:
                return min(found, key=lambda t: (t[0] - lat) ** 2 + ((t[1] - lon) * scale) ** 2)[2]
        return ""


def build(source, target):
    data = Collect()
    # Indeks tačaka na disku: velike zemlje ne staju u memoriju.
    index = target + ".nodes"
    data.apply_file(source, locations=True, idx="sparse_file_array," + index)
    if os.path.exists(index):
        os.remove(index)
    near = Nearest(data.towns)
    db = sqlite3.connect(target)
    db.executescript("""
        DROP TABLE IF EXISTS places; DROP TABLE IF EXISTS fts;
        CREATE TABLE places(id INTEGER PRIMARY KEY, kind INTEGER, cat TEXT, name TEXT, detail TEXT,
                            lat REAL, lon REAL, search TEXT);
    """)
    def row(kind, category, name, detail, lat, lon):
        return (kind, category, name, detail, round(lat, 6), round(lon, 6), search_key(f"{name} {detail}"))

    def rows():
        # Spiskovi se prazne usput, da velike zemlje stanu u memoriju.
        while data.addresses:
            street, number, city, lat, lon = data.addresses.pop()
            yield row(ADDRESS, None, f"{street} {number}", latin(city) if city else near(lat, lon), lat, lon)
        seen = set()
        for name, lat, lon in data.streets:
            town = near(lat, lon)
            if (name, town) not in seen:
                seen.add((name, town))
                yield row(STREET, None, name, town, lat, lon)
        for name, kind, lat, lon in data.towns:
            yield row(TOWN, None, name, "", lat, lon)
        for category, name, lat, lon in data.pois:
            yield row(PLACE_POI, category, name, near(lat, lon), lat, lon)

    db.executemany("INSERT INTO places(kind,cat,name,detail,lat,lon,search) VALUES(?,?,?,?,?,?,?)", rows())
    db.executescript("""
        CREATE INDEX places_cat ON places(cat, lat) WHERE cat IS NOT NULL;
        CREATE VIRTUAL TABLE fts USING fts4(content="places", search);
        INSERT INTO fts(fts) VALUES('rebuild');
        INSERT INTO fts(fts) VALUES('optimize');
    """)
    db.commit()
    db.execute("VACUUM")
    counts = dict(db.execute("SELECT kind, count(*) FROM places GROUP BY kind"))
    print("adrese, ulice, mesta, POI:", [counts.get(k, 0) for k in range(4)])
    db.close()
    return counts


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])

"""Mesta za planer na računaru: pumpe, hrana, smeštaj, prevoji… za celu Evropu u jednom zip-u.
  python3 mesta.py filteri              izrazi za `osmium tags-filter`
  python3 mesta.py izvuci a.pbf a.tsv   mesta jedne zemlje
  python3 mesta.py spoji izlaz a.tsv …  mesta.zip i mesta.json
U zip-u je `<vrsta>/<širina>_<dužina>.json` (ćelija od 1°): [[širina, dužina, naziv, dodatak], …]
"""
import gzip, hashlib, json, math, os, sys, time, zipfile

from pretraga import latin

ANY = None
# (vrsta, naziv kad nema imena, ključ, vrednosti, mora da ima ime)
KINDS = [
    ("fuel", "Pumpa", "amenity", {"fuel"}, False),
    ("moto", "Moto servis", "shop", {"motorcycle", "motorcycle_repair"}, False),
    ("service", "Servis", "shop", {"car_repair", "tyres"}, False),
    ("mparking", "Parking za motore", "amenity", {"motorcycle_parking"}, False),
    ("bakery", "Pekara", "shop", {"bakery", "pastry"}, False),
    ("store", "Prodavnica", "shop", {"supermarket", "convenience", "greengrocer", "general"}, False),
    ("food", "Restoran", "amenity", {"restaurant", "fast_food"}, False),
    ("cafe", "Kafić", "amenity", {"cafe", "bar", "pub"}, False),
    ("toilet", "Toalet", "amenity", {"toilets"}, False),
    ("water", "Voda za piće", "amenity", {"drinking_water"}, False),
    ("money", "Bankomat", "amenity", {"atm", "bank"}, False),
    ("health", "Apoteka / bolnica", "amenity", {"pharmacy", "hospital", "clinic"}, False),
    ("police", "Policija", "amenity", {"police"}, False),
    ("hotel", "Smeštaj", "tourism", {"hotel", "motel", "guest_house", "hostel", "chalet"}, False),
    ("camp", "Kamp", "tourism", {"camp_site", "caravan_site"}, False),
    ("hut", "Planinarski dom", "tourism", {"alpine_hut", "wilderness_hut"}, False),
    ("peak", "Vrh", "natural", {"peak", "volcano"}, True),
    ("pass", "Prevoj", "mountain_pass", {"yes"}, True),
    ("pass", "Prevoj", "natural", {"saddle"}, True),
    ("view", "Vidikovac", "tourism", {"viewpoint"}, False),
    ("sight", "Vodopad", "waterway", {"waterfall"}, False),
    ("sight", "Pećina", "natural", {"cave_entrance"}, True),
    ("sight", "Znamenitost", "tourism", {"attraction", "museum"}, True),
    ("sight", "Znamenitost", "historic", {"monastery", "monument", "castle", "fort", "ruins", "archaeological_site"}, True),
    ("ferry", "Trajekt", "amenity", {"ferry_terminal"}, False),
    ("border", "Granični prelaz", "barrier", {"border_control"}, False),
    ("train", "Železnička stanica", "railway", {"station"}, True),
]


def place(tags):
    """(vrsta, naziv, dodatak) ili None."""
    if tags.get("access") in ("private", "no"):
        return None
    for kind, fallback, key, values, named in KINDS:
        if tags.get(key) not in values:
            continue
        name = tags.get("name:sr-Latn") or tags.get("name:latin") or tags.get("name")
        if named and not name:
            continue
        title = latin(name or tags.get("brand") or tags.get("operator") or fallback)
        extra = []
        if kind in ("peak", "pass", "hut") and tags.get("ele"):
            try:
                extra.append(f"{round(float(tags.get('ele').replace('m', '').replace(',', '.')))} m")
            except ValueError:
                pass
        for k in ("opening_hours", "phone", "contact:phone"):
            if tags.get(k) and len(extra) < 3:
                extra.append(tags.get(k))
        clean = lambda s: " ".join(s.split())
        return kind, clean(title)[:80], clean(" · ".join(dict.fromkeys(extra)))[:120]
    return None


def extract(source, target):
    import osmium

    class Places(osmium.SimpleHandler):
        def __init__(self, out):
            super().__init__()
            self.out = out

        def put(self, tags, lat, lon):
            found = place(tags)
            if found:
                self.out.write(f"{found[0]}\t{lat:.5f}\t{lon:.5f}\t{found[1]}\t{found[2]}\n")

        def node(self, n):
            if len(n.tags):
                self.put(n.tags, n.location.lat, n.location.lon)

        def way(self, w):
            if not len(w.tags):
                return
            p = [(x.lat, x.lon) for x in w.nodes if x.location.valid()]
            if p:
                self.put(w.tags, (min(a for a, _ in p) + max(a for a, _ in p)) / 2, (min(b for _, b in p) + max(b for _, b in p)) / 2)

    with open(target, "w") as out:
        Places(out).apply_file(source, locations=True)


def merge(out, sources):
    cells, count = {}, {}
    for path in sources:
        for line in (gzip.open if path.endswith(".gz") else open)(path, "rt"):
            kind, lat, lon, name, extra = line.rstrip("\n").split("\t")
            lat, lon = float(lat), float(lon)
            # Ista mesta stižu iz dve susedne zemlje; skup ih svodi na jedno.
            cells.setdefault((kind, math.floor(lat), math.floor(lon)), set()).add((lat, lon, name, extra))
    os.makedirs(out, exist_ok=True)
    index, zipped = {}, os.path.join(out, "mesta.zip")
    with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        def write(name, value):
            info = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
        for (kind, y, x), places in sorted(cells.items()):
            write(f"{kind}/{y}_{x}.json", [list(p) if p[3] else list(p[:3]) for p in sorted(places)])
            index.setdefault(kind, []).append(f"{y}_{x}")
            count[kind] = count.get(kind, 0) + len(places)
        write("spisak.json", index)
    with open(zipped, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(out, "mesta.json"), "w") as f:
        json.dump({"sha256": digest, "size": os.path.getsize(zipped), "date": time.strftime("%Y-%m-%d", time.gmtime()), "count": count}, f)
    print(count, os.path.getsize(zipped))


if __name__ == "__main__":
    what, args = sys.argv[1], sys.argv[2:]
    if what == "filteri":
        keys = {}
        for _, _, key, values, _ in KINDS:
            keys.setdefault(key, set()).update(values)
        print(" ".join(f"nw/{k}={','.join(sorted(v))}" for k, v in keys.items()))
    elif what == "izvuci":
        extract(*args)
    elif what == "spoji":
        merge(args[0], args[1:])

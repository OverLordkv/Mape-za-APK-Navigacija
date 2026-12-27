"""Spisak zemalja i pomoćne radnje za pravljenje karata po zemljama.
  python3 zemlje.py matrix                 spisak za GitHub Actions
  python3 zemlje.py region izlaz a.poly …  obris za isecanje karte
  python3 zemlje.py catalog BASE info/*    katalog koji čita aplikacija
"""
import json, os, sys


def _c(group, id, name, *paths):
    return {"group": group, "id": id, "name": name, "paths": list(paths)}


BALKAN = [
    _c("Balkan", "srbija", "Srbija", "serbia"),
    _c("Balkan", "bih", "Bosna i Hercegovina", "bosnia-herzegovina"),
    _c("Balkan", "crna-gora", "Crna Gora", "montenegro"),
    _c("Balkan", "hrvatska", "Hrvatska", "croatia"),
    _c("Balkan", "slovenija", "Slovenija", "slovenia"),
    _c("Balkan", "makedonija", "Severna Makedonija", "macedonia"),
    _c("Balkan", "albanija", "Albanija", "albania"),
    _c("Balkan", "kosovo", "Kosovo", "kosovo"),
    _c("Balkan", "bugarska", "Bugarska", "bulgaria"),
    _c("Balkan", "rumunija", "Rumunija", "romania"),
    _c("Balkan", "grcka", "Grčka", "greece"),
]

# Sve balkanske zemlje zajedno, da rutiranje radi i preko granica.
COUNTRIES = [_c("Balkan", "balkan", "Ceo Balkan (rute preko granica)", *[p for c in BALKAN for p in c["paths"]])] + BALKAN + [
    _c("Evropa", "madjarska", "Mađarska", "hungary"),
    _c("Evropa", "austrija", "Austrija", "austria"),
    _c("Evropa", "slovacka", "Slovačka", "slovakia"),
    _c("Evropa", "ceska", "Češka", "czech-republic"),
    _c("Evropa", "poljska", "Poljska", "poland"),
    _c("Evropa", "nemacka", "Nemačka", "germany"),
    _c("Evropa", "svajcarska", "Švajcarska", "switzerland"),
    _c("Evropa", "lihtenstajn", "Lihtenštajn", "liechtenstein"),
    _c("Evropa", "italija", "Italija", "italy"),
    _c("Evropa", "francuska", "Francuska", "france"),
    _c("Evropa", "andora", "Andora", "andorra"),
    _c("Evropa", "spanija", "Španija", "spain"),
    _c("Evropa", "portugalija", "Portugalija", "portugal"),
    _c("Evropa", "holandija", "Holandija", "netherlands"),
    _c("Evropa", "belgija", "Belgija", "belgium"),
    _c("Evropa", "luksemburg", "Luksemburg", "luxembourg"),
    _c("Evropa", "britanija", "Velika Britanija", "great-britain"),
    _c("Evropa", "irska", "Irska i Severna Irska", "ireland-and-northern-ireland"),
    _c("Evropa", "danska", "Danska", "denmark"),
    _c("Evropa", "norveska", "Norveška", "norway"),
    _c("Evropa", "svedska", "Švedska", "sweden"),
    _c("Evropa", "finska", "Finska", "finland"),
    _c("Evropa", "estonija", "Estonija", "estonia"),
    _c("Evropa", "letonija", "Letonija", "latvia"),
    _c("Evropa", "litvanija", "Litvanija", "lithuania"),
    _c("Evropa", "belorusija", "Belorusija", "belarus"),
    _c("Evropa", "ukrajina", "Ukrajina", "ukraine"),
    _c("Evropa", "moldavija", "Moldavija", "moldova"),
    _c("Evropa", "turska", "Turska", "turkey"),
    _c("Evropa", "kipar", "Kipar", "cyprus"),
    _c("Evropa", "malta", "Malta", "malta"),
    _c("Evropa", "island", "Island", "iceland"),
]


def region(polys):
    """Geofabrik .poly fajlovi u jedan GeoJSON MultiPolygon; '!' označava rupu."""
    shapes = []
    for text in polys:
        lines = iter(text.split("\n")[1:])
        for line in lines:
            name = line.strip()
            if not name or name == "END":
                continue
            ring = []
            for point in lines:
                if point.strip() == "END":
                    break
                ring.append([float(v) for v in point.split()[:2]])
            if ring[0] != ring[-1]:
                ring.append(ring[0])
            if name.startswith("!") and shapes:
                shapes[-1].append(ring)
            else:
                shapes.append([ring])
    return {"type": "MultiPolygon", "coordinates": shapes}


def stale(assets, *infos):
    """Fajlovi izdanja koji ne pripadaju ni novoj ni prethodnoj verziji; prethodna ostaje zbog skidanja u toku."""
    keep = {n for info in infos for f in info.values() for n in [*f["parts"], f.get("pieces")]}
    return [a for a in assets if a not in keep and not a.endswith(".json")]


def catalog(infos, base):
    countries = []
    for c in COUNTRIES:
        info = infos.get(c["id"])
        if not info or "map" not in info:
            continue
        at = f"{base}zemlja-{c['id']}/"
        files = {}
        for kind, f in info.items():
            files[kind] = {"size": f["size"], "parts": [at + p for p in f["parts"]]}
            if f.get("id"):
                files[kind]["id"] = f["id"]
            # Spisak delova, da aplikacija pri ažuriranju skine samo razlike.
            if f.get("pieces"):
                files[kind].update(pieces=at + f["pieces"], cut=f["cut"])
        countries.append({"id": c["id"], "name": c["name"], "group": c["group"], "files": files})
    return {"countries": countries}


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    if command == "matrix":
        only = args[0].split() if args else []
        print(json.dumps([{"id": c["id"], "name": c["name"], "paths": " ".join(c["paths"])}
                          for c in COUNTRIES if not only or c["id"] in only]))
    elif command == "region":
        print(json.dumps(region([open(p).read() for p in args[1:]])), file=open(args[0], "w"))
    elif command == "stale":
        print("\n".join(stale(args[0].split(), *[json.load(open(p)) for p in args[1:]])))
    elif command == "catalog":
        infos = {os.path.basename(p)[:-5]: json.load(open(p)) for p in args[1:]}
        print(json.dumps(catalog(infos, args[0]), ensure_ascii=False))

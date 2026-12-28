import json, os, tempfile, zipfile
from mesta import extract, merge, place

assert place({"amenity": "fuel", "brand": "NIS", "opening_hours": "24/7"}) == ("fuel", "NIS", "24/7")
assert place({"amenity": "fuel", "name": "Пумпа Ђока"})[1] == "Pumpa Đoka"
assert place({"natural": "peak"}) is None
assert place({"natural": "peak", "name": "Титов врх", "ele": "2747.0"}) == ("peak", "Titov vrh", "2747 m")
assert place({"mountain_pass": "yes", "name": "Čakor", "ele": "oko"}) == ("pass", "Čakor", "")
assert place({"amenity": "toilets", "access": "private"}) is None
assert place({"amenity": "parking"}) is None
d = tempfile.mkdtemp()
osm = os.path.join(d, "a.osm")
open(osm, "w").write("""<osm version="0.6"><node id="1" version="1" lat="43.5" lon="20.5"><tag k="amenity" v="fuel"/><tag k="name" v="A&#9;B"/></node>
<node id="2" version="1" lat="-0.5" lon="-0.25"/><node id="3" version="1" lat="-0.7" lon="-0.35"/>
<way id="9" version="1"><nd ref="2"/><nd ref="3"/><tag k="tourism" v="hotel"/></way></osm>""")
a = os.path.join(d, "a.tsv")
extract(osm, a)
merge(d, [a, a])
z = zipfile.ZipFile(os.path.join(d, "mesta.zip"))
assert json.loads(z.read("spisak.json")) == {"fuel": ["43_20"], "hotel": ["-1_-1"]}
assert json.loads(z.read("fuel/43_20.json")) == [[43.5, 20.5, "A B"]]
assert json.loads(z.read("hotel/-1_-1.json")) == [[-0.6, -0.3, "Smeštaj"]]
first = json.load(open(os.path.join(d, "mesta.json")))
merge(d, [a])
assert json.load(open(os.path.join(d, "mesta.json")))["sha256"] == first["sha256"], "isti podaci daju isti fajl"
print("ok")

import os, sqlite3, tempfile, unittest
import pretraga

OSM = """<?xml version="1.0"?><osm version="0.6">
<node id="1" lat="44.80" lon="20.46"><tag k="place" v="city"/><tag k="name" v="Београд"/></node>
<node id="2" lat="44.81" lon="20.47"><tag k="addr:housenumber" v="12"/><tag k="addr:street" v="Кнеза Милоша"/></node>
<node id="3" lat="44.82" lon="20.45"><tag k="amenity" v="fuel"/></node>
<node id="4" lat="44.83" lon="20.45"/><node id="5" lat="44.84" lon="20.45"/>
<way id="6"><nd ref="4"/><nd ref="5"/><tag k="highway" v="residential"/><tag k="name" v="Ђорђа Чворовића"/></way>
</osm>"""


EXTRA = """<?xml version="1.0"?><osm version="0.6">
<node id="1" lat="44.1" lon="20.1"><tag k="tourism" v="camp_site"/></node>
<node id="2" lat="44.2" lon="20.2"><tag k="natural" v="spring"/><tag k="name" v="Studenac"/></node>
<node id="3" lat="44.3" lon="20.3"><tag k="natural" v="spring"/><tag k="drinking_water" v="no"/></node>
</osm>"""


CAMERA = """<?xml version="1.0"?><osm version="0.6">
<node id="1" lat="44.1" lon="20.1"><tag k="highway" v="speed_camera"/></node>
</osm>"""


class Test(unittest.TestCase):
    def test_keeps_speed_cameras(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = os.path.join(folder, "a.osm"), os.path.join(folder, "a.db")
            open(source, "w").write(CAMERA)
            pretraga.build(source, target)
            found = sqlite3.connect(target).execute("SELECT cat, name FROM places").fetchall()
            self.assertEqual([("camera", "Kamera")], found)

    def test_camps_and_springs_are_separate_categories(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = os.path.join(folder, "a.osm"), os.path.join(folder, "a.db")
            open(source, "w").write(EXTRA)
            pretraga.build(source, target)
            found = sqlite3.connect(target).execute("SELECT cat, name FROM places ORDER BY lat").fetchall()
            self.assertEqual([("camp", "Kamp"), ("water", "Studenac")], found)

    def test_builds_searchable_database(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = os.path.join(folder, "a.osm"), os.path.join(folder, "a.db")
            open(source, "w").write(OSM)
            pretraga.build(source, target)
            db = sqlite3.connect(target)
            find = lambda q: db.execute(
                "SELECT name, detail FROM places JOIN fts ON places.id = fts.rowid WHERE fts MATCH ?", (q,)).fetchall()
            self.assertEqual([("Kneza Miloša 12", "Beograd")], find("knez* milo* 12*"))
            self.assertEqual([("Đorđa Čvorovića", "Beograd")], find("djordja*"))
            self.assertEqual([("fuel", "Pumpa")], db.execute("SELECT cat, name FROM places WHERE cat IS NOT NULL").fetchall())


if __name__ == "__main__":
    unittest.main()

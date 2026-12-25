import os, sqlite3, tempfile, unittest
import zabrane

NODES = '<node id="1" lat="44.0" lon="20.0"/><node id="2" lat="44.001" lon="20.0"/><node id="3" lat="44.002" lon="20.001"/>'


def rows(*ways):
    """Svaki put je recnik oznaka; vraca (kind, cond, name)."""
    xml = '<?xml version="1.0"?><osm version="0.6">' + NODES
    for i, tags in enumerate(ways):
        xml += f'<way id="{10 + i}"><nd ref="1"/><nd ref="2"/><nd ref="3"/>'
        xml += "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items()) + "</way>"
    with tempfile.TemporaryDirectory() as folder:
        source, target = os.path.join(folder, "a.osm"), os.path.join(folder, "a.db")
        with open(source, "w") as f:
            f.write(xml + "</osm>")
        zabrane.build([source], target)
        db = sqlite3.connect(target)
        found = db.execute("SELECT kind, cond, name FROM bans ORDER BY id").fetchall()
        db.close()
        return found


def decode(shape):
    """Kao decodeShape u aplikaciji."""
    points, at, last = [], 0, [0, 0]
    while at < len(shape):
        for i in (0, 1):
            value = shift = 0
            while True:
                b = ord(shape[at]) - 63
                at += 1
                value |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            last[i] += ~(value >> 1) if value & 1 else value >> 1
        points.append((last[0] / 1e6, last[1] / 1e6))
    return points


class Test(unittest.TestCase):
    def test_moto_ban(self):
        self.assertEqual([("moto", "", "Zlatiborska")],
                         rows({"highway": "secondary", "motorcycle": "no", "name": "Златиборска"}))

    def test_ordinary_road_and_moto_allowed(self):
        self.assertEqual([], rows({"highway": "primary"}, {"highway": "primary", "motor_vehicle": "no", "motorcycle": "yes"}))

    def test_footways_are_ignored(self):
        self.assertEqual([], rows({"highway": "footway", "motor_vehicle": "no"}))

    def test_season(self):
        self.assertEqual([("season", "Nov 01-Apr 30", "")],
                         rows({"highway": "secondary", "motor_vehicle:conditional": "no @ (Nov 01-Apr 30)"}))

    def test_hours(self):
        self.assertEqual([("time", "Sa,Su 08:00-18:00", "")],
                         rows({"highway": "tertiary", "motorcycle:conditional": "no @ (Sa,Su 08:00-18:00)"}))

    def test_weight_is_not_for_motorcycles(self):
        self.assertEqual([], rows({"highway": "primary", "vehicle:conditional": "no @ (weight>7.5)"}))

    def test_moto_condition_wins_over_general(self):
        self.assertEqual([], rows({"highway": "primary", "motorcycle:conditional": "yes @ (Mo-Su)",
                                   "motor_vehicle:conditional": "no @ (22:00-06:00)"}))

    def test_allowed_only_in_season(self):
        self.assertEqual([("season", "!May-Oct", "")],
                         rows({"highway": "unclassified", "motor_vehicle": "no", "motor_vehicle:conditional": "yes @ (May-Oct)"}))

    def test_construction(self):
        self.assertEqual([("closed", "", "")], rows({"highway": "construction", "construction": "primary"}))

    def test_shape_and_box(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = os.path.join(folder, "a.osm"), os.path.join(folder, "a.db")
            with open(source, "w") as f:
                f.write('<?xml version="1.0"?><osm version="0.6">' + NODES + '<way id="9"><nd ref="1"/><nd ref="2"/><nd ref="3"/>'
                        '<tag k="highway" v="primary"/><tag k="motorcycle" v="no"/></way></osm>')
            zabrane.build([source], target)
            db = sqlite3.connect(target)
            row = db.execute("SELECT south, west, north, east, shape FROM bans").fetchone()
            db.close()
            self.assertEqual((44.0, 20.0, 44.002, 20.001), row[:4])
            self.assertEqual([(44.0, 20.0), (44.001, 20.0), (44.002, 20.001)], decode(row[4]))


if __name__ == "__main__":
    unittest.main()

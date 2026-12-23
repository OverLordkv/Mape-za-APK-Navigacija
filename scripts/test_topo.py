import json, os, tempfile, unittest

import topo

# Kvadrat koji pokriva delove četiri polja od jednog stepena.
SQUARE = {"type": "MultiPolygon", "coordinates": [[[[18.5, 42.5], [19.5, 42.5], [19.5, 43.5], [18.5, 43.5], [18.5, 42.5]]]]}


class TopoTest(unittest.TestCase):
    def test_height_files_cover_the_region(self):
        self.assertEqual(
            sorted(topo.hgt_names(SQUARE)),
            ["N42/N42E018", "N42/N42E019", "N43/N43E018", "N43/N43E019"],
        )

    def test_west_and_south_names(self):
        west = {"type": "MultiPolygon", "coordinates": [[[[-8.5, -1.5], [-8.4, -1.5], [-8.4, -1.4], [-8.5, -1.5]]]]}
        self.assertEqual(topo.hgt_names(west), ["S02/S02W009"])

    def test_relief_tiles_touch_the_region(self):
        self.assertEqual(topo.relief_tiles(SQUARE, 1), [(1, 1, 0)])
        many = topo.relief_tiles(SQUARE, 10)
        self.assertIn((10, 566, 376), many)
        self.assertNotIn((10, 0, 0), many)
        self.assertTrue(12 <= len(many) <= 20, len(many))

    def test_contour_gets_index_flag_and_minimum_zoom(self):
        def run(ele):
            line = json.dumps({"type": "Feature", "properties": {"ele": ele},
                               "geometry": {"type": "LineString", "coordinates": [[19, 43], [19.1, 43]]}})
            return json.loads(topo.contour_feature(line))
        self.assertEqual(run(500.0)["properties"], {"ele": 500, "idx": 1})
        self.assertEqual(run(500.0)["tippecanoe"], {"minzoom": 10})
        self.assertEqual(run(520.0)["properties"], {"ele": 520, "idx": 0})
        self.assertEqual(run(520.0)["tippecanoe"], {"minzoom": 12})
        self.assertIsNone(topo.contour_feature(json.dumps({"type": "Feature", "properties": {"ele": 0.0},
                                                           "geometry": {"type": "LineString", "coordinates": []}})))

    def test_relief_archive_is_readable(self):
        from pmtiles.reader import MmapSource, Reader
        path = os.path.join(tempfile.mkdtemp(), "r.pmtiles")
        topo.write_relief(path, {(5, 17, 11): b"b", (5, 16, 11): b"a"}, SQUARE)
        with open(path, "rb") as f:
            reader = Reader(MmapSource(f))
            self.assertEqual(reader.get(5, 16, 11), b"a")
            self.assertEqual(reader.header()["max_zoom"], 5)

    def test_catalog_lists_only_complete_countries(self):
        full = {"contours": {"size": 2, "parts": ["contours.pmtiles"]}, "relief": {"size": 3, "parts": ["relief.pmtiles"]}}
        result = topo.catalog({"srbija": full, "bih": {"relief": full["relief"]}}, "https://x/")
        self.assertEqual([c["id"] for c in result["countries"]], ["srbija"])
        self.assertEqual(result["countries"][0]["files"]["relief"]["parts"], ["https://x/topo-srbija/relief.pmtiles"])


if __name__ == "__main__":
    unittest.main()

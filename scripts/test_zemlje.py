import json, unittest
import zemlje

POLY = """srbija
1
   1.8E+01   4.2E+01
   2.3E+01   4.2E+01
   2.3E+01   4.6E+01
END
!2
   2.0E+01   4.3E+01
   2.1E+01   4.3E+01
   2.1E+01   4.4E+01
END
END
"""


class Test(unittest.TestCase):
    def test_reads_geofabrik_outline_with_hole(self):
        shape = zemlje.region([POLY, POLY])
        self.assertEqual("MultiPolygon", shape["type"])
        self.assertEqual(2, len(shape["coordinates"]))
        outer, hole = shape["coordinates"][0]
        self.assertEqual([18.0, 42.0], outer[0])
        self.assertEqual(outer[0], outer[-1])
        self.assertEqual([20.0, 43.0], hole[0])

    def test_every_country_has_unique_id_and_source(self):
        ids = [c["id"] for c in zemlje.COUNTRIES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(c["paths"] and c["name"] and c["group"] in ("Balkan", "Evropa") for c in zemlje.COUNTRIES))
        self.assertIn("serbia", next(c for c in zemlje.COUNTRIES if c["id"] == "balkan")["paths"])

    def test_catalog_lists_only_countries_with_map(self):
        base = "https://x/"
        infos = {"srbija": {"map": {"parts": ["a.00", "a.01"], "size": 5}},
                 "nemacka": {"search": {"parts": ["s"], "size": 1}}}
        catalog = zemlje.catalog(infos, base)
        self.assertEqual(["srbija"], [c["id"] for c in catalog["countries"]])
        self.assertEqual([base + "zemlja-srbija/a.00", base + "zemlja-srbija/a.01"],
                         catalog["countries"][0]["files"]["map"]["parts"])

    def test_catalog_offers_differences_and_old_files_go_away(self):
        f = {"parts": ["k-2.pmtiles"], "size": 5, "id": "ab", "pieces": "k-2.pmtiles.delovi", "cut": 9}
        got = zemlje.catalog({"srbija": {"map": f, "routes": {"parts": ["r"], "size": 1}}}, "b/")["countries"][0]["files"]
        self.assertEqual({"size": 5, "parts": ["b/zemlja-srbija/k-2.pmtiles"], "id": "ab", "pieces": "b/zemlja-srbija/k-2.pmtiles.delovi", "cut": 9}, got["map"])
        self.assertEqual({"size", "parts"}, set(got["routes"]))
        self.assertEqual(["k-0"], zemlje.stale(["k-0", "k-1", "k-2.pmtiles", "k-2.pmtiles.delovi", "srbija.json"], {"map": {"parts": ["k-1"]}}, {"map": f}))


if __name__ == "__main__":
    unittest.main()

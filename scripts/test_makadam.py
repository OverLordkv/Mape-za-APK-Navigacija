from makadam import grade


def test(tags, want):
    got = grade(tags)
    assert got == want, (tags, got, want)


# Ocena traga ide pravo iz tracktype.
for n in range(1, 6):
    test({"highway": "track", "tracktype": f"grade{n}"}, n)
# Asfalt nije makadam, ma šta drugo pisalo; propao asfalt sa tracktype=grade1 jeste.
test({"highway": "track", "surface": "asphalt"}, None)
test({"highway": "track", "surface": "asphalt", "tracktype": "grade1"}, None)
test({"highway": "residential"}, None)
test({"highway": "secondary", "surface": "concrete:plates"}, None)
# Običan put bez asfalta.
test({"highway": "unclassified", "surface": "compacted"}, 1)
test({"highway": "unclassified", "surface": "gravel"}, 2)
test({"highway": "tertiary", "surface": "unpaved"}, 3)
test({"highway": "track", "surface": "dirt"}, 3)
test({"highway": "track", "surface": "grass"}, 4)
test({"highway": "track", "surface": "mud"}, 5)
# Tracktype je pouzdaniji od podloge.
test({"highway": "track", "surface": "ground", "tracktype": "grade2"}, 2)
# Loša prohodnost pogoršava ocenu, dobra je ne popravlja.
test({"highway": "track", "tracktype": "grade2", "smoothness": "horrible"}, 5)
test({"highway": "track", "tracktype": "grade3", "smoothness": "good"}, 3)
test({"highway": "track", "tracktype": "grade2", "smoothness": "very_horrible"}, 6)
test({"highway": "track", "smoothness": "impassable"}, 6)
# Zemljani put bez ijedne oznake: ne zna se.
test({"highway": "track"}, 0)
test({"highway": "footway", "surface": "gravel"}, None)
test({"highway": "service", "surface": "gravel"}, None)
print("ok")

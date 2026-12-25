"""Offline tests. Run from the skill folder: python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import town_map as tm  # noqa: E402

BOX = (0, 0, 100, 100)
SVG = "{http://www.w3.org/2000/svg}"


def geom(points):
    return [{"lon": x, "lat": y} for x, y in points]


def way(number, tags, points):
    return {"type": "way", "id": number, "tags": tags, "geometry": geom(points)}


def square(x, y, r):
    return [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r), (x - r, y - r)]


def reply(title="Test & <Town>"):
    outer, hole = square(20, -30, 0.01), square(20, -30, 0.004)
    lake = {"type": "relation", "id": 9, "tags": {"type": "multipolygon", "natural": "water"}, "members": [
        {"type": "way", "ref": 1, "role": "outer", "geometry": geom(outer[:3])},
        {"type": "way", "ref": 2, "role": "outer", "geometry": geom(outer[2:][::-1])},
        {"type": "way", "ref": 3, "role": "inner", "geometry": geom(hole)}]}
    torn = {"type": "relation", "id": 10, "tags": {"type": "multipolygon", "natural": "water"}, "members": [
        {"type": "way", "ref": 4, "role": "outer", "geometry": geom(outer[:3])}]}
    box = ",".join(map(str, tm.map_box(-30, 20, 3)))
    return {"elements": [
        {"type": "town_map", "id": 1, "tags": {"title": title, "subtitle": "Here", "lat": "-30",
                                               "lon": "20", "radius": "3", "box": box}},
        way(11, {"highway": "primary", "name": "<script>"}, [(19.9, -30.02), (20.1, -30.02)]),
        way(12, {"highway": "residential"}, [(20, -30.03), (20, -29.97)]),
        lake, torn]}


def is_sea(rings, point):
    return sum(tm.inside(point, r) for r in rings) % 2 == 1


class Projection(unittest.TestCase):
    def test_shape_is_true_at_high_latitude(self):
        view = tm.make_view({"lat": 60.0, "lon": 10.0, "radius": 5}, "post")
        self.assertEqual(tm.project(10, 60, view), (view["cx"], view["cy"]))
        east = tm.project(10.01, 60, view)[0] - view["cx"]
        north = view["cy"] - tm.project(10, 60.01, view)[1]
        self.assertAlmostEqual(east / north, math.cos(math.radians(60)), places=6)

    def test_radius_reaches_the_side_edge(self):
        view = tm.make_view({"lat": -31.6, "lon": 28.8, "radius": 5}, "post")
        lon = 28.8 + 5 / (tm.KM_PER_DEG * math.cos(math.radians(31.6)))
        self.assertAlmostEqual(tm.project(lon, -31.6, view)[0], 1080, places=5)

    def test_download_covers_both_poster_sizes(self):
        meta = {"lat": -31.6, "lon": 28.8, "radius": 5}
        s, w, n, e = tm.map_box(-31.6, 28.8, 5)
        for size in tm.SIZES:
            view = tm.make_view(meta, size)
            left, top = tm.project(w, n, view)
            right, bottom = tm.project(e, s, view)
            self.assertTrue(left <= view["box"][0] and top <= view["box"][1])
            self.assertTrue(right >= view["box"][2] and bottom >= view["box"][3])


class Shapes(unittest.TestCase):
    def test_rings_join_in_any_direction(self):
        sq = square(0, 0, 1)
        rings = tm.assemble_rings([sq[:2], sq[1:4][::-1], sq[3:]])
        self.assertEqual(len(rings), 1)
        self.assertEqual(abs(tm.signed_area(rings[0])), 4)

    def test_open_ring_is_refused(self):
        self.assertIsNone(tm.assemble_rings([square(0, 0, 1)[:4]]))

    def test_hole_and_island_in_hole(self):
        groups = tm.group_rings([square(0, 0, 9), square(0, 0, 5), square(0, 0, 2)])
        self.assertEqual(sorted(len(g) for g in groups), [1, 2])

    def test_multipolygon_keeps_hole_and_drops_torn_shape(self):
        features, broken = tm.to_features(reply())
        water = [f for f in features if f["properties"]["layer"] == "water"]
        self.assertEqual(broken, 1)
        self.assertEqual(len(water), 1)
        self.assertEqual(len(water[0]["geometry"]["coordinates"][0]), 2)

    def test_open_water_way_is_not_filled(self):
        data = {"elements": [way(1, {"natural": "water"}, [(0, 0), (1, 0), (1, 1)])]}
        self.assertEqual(tm.to_features(data)[0], [])

    def test_line_that_leaves_and_returns_is_cut(self):
        pieces = tm.clip_line([(50, 50), (150, 50), (150, 60), (50, 60)], BOX)
        self.assertEqual(pieces, [[(50, 50), (100, 50)], [(100, 60), (50, 60)]])

    def test_ring_is_cut_to_box(self):
        self.assertAlmostEqual(abs(tm.signed_area(tm.clip_ring(square(100, 50, 10), BOX))), 200)


class Sea(unittest.TestCase):
    """Page coordinates: y points down. Water is on the right of the line."""

    def test_sea_side(self):
        east = tm.sea_rings([[(50, 110), (50, -10)]], BOX)  # going up the page
        self.assertTrue(is_sea(east, (75, 50)))
        self.assertFalse(is_sea(east, (25, 50)))
        west = tm.sea_rings([[(50, -10), (50, 110)]], BOX)
        self.assertTrue(is_sea(west, (25, 50)))
        self.assertFalse(is_sea(west, (75, 50)))

    def test_pieces_join_and_corner_is_filled(self):
        sea = tm.sea_rings([[(50, 50), (110, 50)], [(50, 110), (50, 50)]], BOX)
        self.assertTrue(is_sea(sea, (75, 75)))
        self.assertFalse(is_sea(sea, (25, 25)))
        self.assertFalse(is_sea(sea, (75, 25)))

    def test_channel_between_2_coasts(self):
        sea = tm.sea_rings([[(30, 110), (30, -10)], [(70, -10), (70, 110)]], BOX)
        self.assertEqual([is_sea(sea, (x, 50)) for x in (10, 50, 90)], [False, True, False])

    def test_island_town(self):
        island = square(50, 50, 20)[::-1]
        self.assertLess(tm.signed_area(island), 0)
        sea = tm.sea_rings([island], BOX)
        self.assertTrue(is_sea(sea, (5, 5)))
        self.assertFalse(is_sea(sea, (50, 50)))

    def test_island_off_a_coast(self):
        sea = tm.sea_rings([[(30, 110), (30, -10)], square(70, 50, 5)[::-1]], BOX)
        self.assertEqual([is_sea(sea, (x, 50)) for x in (10, 50, 70)], [False, True, False])

    def test_broken_coast_is_left_out(self):
        self.assertIsNone(tm.sea_rings([[(50, 110), (50, 50)]], BOX))

    def test_no_coast(self):
        self.assertEqual(tm.sea_rings([], BOX), [])

    def test_sea_over_streets_is_left_out(self):
        meta = {"title": "T", "lat": -30.0, "lon": 20.0, "radius": 3}
        streets = [way(i, {"highway": "residential"}, [(20.01, -30.01), (20.02, -30.0)]) for i in range(30, 40)]
        wrong = {"elements": streets + [way(21, {"natural": "coastline"}, [(20, -30.3), (20, -29.7)])]}
        svg, notes = tm.render(tm.to_features(wrong)[0], meta)
        self.assertNotIn('id="sea"', svg)
        self.assertTrue(any("sea" in n for n in notes))


class Poster(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)

    def run_tool(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("went online")), \
                mock.patch.object(sys, "argv", ["town_map.py"] + [str(a) for a in args]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = tm.main()
        return code, out.getvalue() + err.getvalue()

    def test_escaping(self):
        for title in ('<script>"x"</script> & \'y\'', "東京 <b>&", "bad\x00\x0b\ud800text"):
            meta = {"title": title, "subtitle": "<i>&", "lat": -30.0, "lon": 20.0, "radius": 3}
            svg, _ = tm.render(tm.to_features(reply())[0], meta)
            root = ET.fromstring(svg.encode("utf-8"))
            names = {e.tag.replace(SVG, "") for e in root.iter()}
            self.assertFalse(names & {"script", "b", "i"})

    def test_credit_is_visible_text(self):
        for theme in tm.THEMES:
            for size in tm.SIZES:
                svg, _ = tm.render([], {"title": "T", "lat": 1.0, "lon": 1.0, "radius": 3}, theme, size)
                text = " ".join("".join(t.itertext()) for t in ET.fromstring(svg).iter(SVG + "text"))
                self.assertIn("© OpenStreetMap contributors", text)
                self.assertIn("Made with GeoKeys open maps", text)

    def test_input_raw_then_geojson_without_internet(self):
        raw = self.path / "town.json"
        raw.write_text(json.dumps(reply()), encoding="utf-8")
        code, text = self.run_tool("--input", raw, "--out", self.path / "a.svg")
        self.assertEqual(code, 0, text)
        self.assertIn("1 broken", text)
        self.assertTrue((self.path / "a.geojson").exists())
        code, text = self.run_tool("--input", self.path / "a.geojson", "--out", self.path / "b.svg")
        self.assertEqual(code, 0, text)
        self.assertEqual((self.path / "a.svg").read_text("utf-8"), (self.path / "b.svg").read_text("utf-8"))
        code, _ = self.run_tool("--input", self.path / "a.geojson", "--size", "story", "--theme", "lagoon",
                                "--out", self.path / "c.svg")
        self.assertEqual(ET.parse(self.path / "c.svg").getroot().get("height"), "1920")

    def test_bad_input_is_explained(self):
        bad = self.path / "bad.json"
        for content in ("not json", "[]", "{}", '{"type":"FeatureCollection","town_map":{},"features":[1]}'):
            bad.write_text(content)
            code, text = self.run_tool("--input", bad)
            self.assertEqual(code, 1)
            self.assertIn("Sorry:", text)
        self.assertEqual(self.run_tool("--input", self.path / "none.json")[0], 1)

    def test_saved_file_never_stretched_past_its_area(self):
        raw = self.path / "town.json"
        raw.write_text(json.dumps(reply()), encoding="utf-8")
        code, text = self.run_tool("--input", raw, "--radius", 9, "--out", self.path / "a.svg")
        self.assertEqual(code, 1)
        self.assertIn("does not cover", text)


class Services(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": folder.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.place = {"title": 'A "B"', "subtitle": "", "lat": -31.6, "lon": 28.8, "radius": 3, "relation": None}

    def test_errors_in_plain_words(self):
        cases = [(urllib.error.HTTPError("u", 429, "", {}, None), "too many requests"),
                 (urllib.error.HTTPError("u", 504, "", {}, None), "overloaded"),
                 (urllib.error.URLError(OSError("no route")), "no internet"),
                 (TimeoutError("timed out"), "too long")]
        for error, words in cases:
            with mock.patch("urllib.request.urlopen", side_effect=error):
                with self.assertRaisesRegex(tm.MapError, words):
                    tm.fetch_json("https://example.test", "The service")

    def test_second_server_then_cache(self):
        calls = []

        def answer(url, *_, **__):
            calls.append(url)
            if len(calls) == 1:
                raise tm.MapError("overloaded")
            return reply()
        with mock.patch.object(tm, "fetch_json", side_effect=answer), \
                contextlib.redirect_stderr(io.StringIO()):
            tm.fetch_map(self.place, False, None, False)
            tm.fetch_map(self.place, False, None, False)
        self.assertEqual(calls, [tm.OVERPASS, tm.MIRROR % "api-af"])

    def test_unfinished_reply_is_refused(self):
        data = dict(reply(), remark="runtime error: Query timed out")
        with self.assertRaisesRegex(tm.MapError, "incomplete"):
            tm.check_reply(data)

    def test_place_not_found_or_not_a_town(self):
        with self.assertRaisesRegex(tm.MapError, "Could not find"):
            tm.pick_place("Xyz", [])
        with self.assertRaisesRegex(tm.MapError, "not a town"):
            tm.pick_place("Xyz", [{"category": "highway", "addresstype": "road", "display_name": "Xyz Road"}])

    def test_searches_are_1_second_apart(self):
        folder = tm.cache_dir()
        tm.wait_turn(folder)
        with mock.patch.object(tm.time, "sleep") as sleep:
            tm.wait_turn(folder)
        self.assertGreater(sleep.call_args[0][0], 0.9)

    def test_query_text_is_quoted(self):
        self.assertIn('title="A \\"B\\""', tm.build_query(self.place, False))

    def test_user_agent_names_only_the_tool(self):
        self.assertRegex(tm.USER_AGENT, r"^geokeys-town-map/[\d.]+ \(\+https://github\.com/geokeys-media/geokeys-maps\)$")


class DamagedInput(unittest.TestCase):
    """A damaged file gives a plain message, never a traceback."""

    def read(self, **changes):
        meta = {"title": "A", "lat": -30.0, "lon": 20.0, "radius": 1.0, "box": [-31, 19, -29, 21]}
        meta.update(changes.pop("meta", {}))
        feature = {"type": "Feature", "properties": {"layer": "road", "kind": "minor"},
                   "geometry": {"type": "LineString", "coordinates": changes.get("line", [[20, -30], [20.001, -30]])}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.geojson"
            path.write_text(json.dumps({"type": "FeatureCollection", "town_map": meta, "features": [feature]}))
            return tm.read_input(str(path))

    def test_good_file(self):
        self.assertEqual(self.read()[1]["lat"], -30.0)

    def test_bad_files(self):
        nan = float("nan")
        for bad in ({"meta": {"lat": "here"}}, {"meta": {"radius": None}}, {"meta": {"lon": nan}},
                    {"meta": {"box": [1, 2]}}, {"meta": {"title": 5}}, {"line": [[20, nan], [20, -30]]},
                    {"line": [["x", 1], [2, 3]]}, {"line": [[20], [21]]}, {"line": 7}):
            with self.subTest(bad), self.assertRaises(tm.MapError):
                self.read(**bad)


class SavedLook(unittest.TestCase):
    def draw(self, folder, saved, *args):
        meta = {"title": "A", "lat": -30.0, "lon": 20.0, "radius": 1.0, "box": [-31, 19, -29, 21]}
        meta.update(saved)
        path, out = Path(folder) / "a.geojson", Path(folder) / "b.svg"
        path.write_text(json.dumps({"type": "FeatureCollection", "town_map": meta, "features": []}))
        with mock.patch.object(tm, "render", return_value=("<svg/>", [])) as render, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tm.run(["--input", str(path), "--out", str(out), *args]), 0)
        return render.call_args[0][2:4]

    def test_saved_theme_and_size(self):
        with tempfile.TemporaryDirectory() as folder:
            look = {"theme": "lagoon", "size": "story"}
            self.assertEqual(self.draw(folder, look), ("lagoon", "story"))
            self.assertEqual(self.draw(folder, look, "--theme", "jacaranda", "--size", "post"), ("jacaranda", "post"))
            self.assertEqual(self.draw(folder, {}), ("veld", "post"))
            self.assertEqual(self.draw(folder, {"theme": ["x"], "size": 3}), ("veld", "post"))
        kept = json.loads(tm.to_geojson([], {"theme": "lagoon", "size": "story"}))["town_map"]
        self.assertEqual(kept, {"theme": "lagoon", "size": "story"})


class Servers(unittest.TestCase):
    def test_backup_by_place(self):
        for lat, lon, name in ((-31.6, 28.8, "api-af"), (41.0, 28.95, "api"), (25.2, 55.27, "api-as"),
                               (18.0, -76.8, "api-ca"), (37.39, -5.99, "api"), (55.75, 37.6, "api")):
            urls = tm.overpass_servers({"lat": lat, "lon": lon, "radius": 3.0}, None)
            self.assertIn("/%s/" % name, urls[-1])


if __name__ == "__main__":
    unittest.main()

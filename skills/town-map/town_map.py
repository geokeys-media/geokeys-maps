#!/usr/bin/env python3
"""Draw a poster map of any town in the world from OpenStreetMap data.

    python3 town_map.py "Mthatha, South Africa"

Python 3.9 or newer. No packages to install. Writes 2 files:
  <town>.svg       the poster
  <town>.geojson   the map data, which --input can redraw without internet

Map data: (c) OpenStreetMap contributors, ODbL 1.0, openstreetmap.org/copyright
Place search: Nominatim. Read the rules before heavy use:
  https://operations.osmfoundation.org/policies/nominatim/
"""
import argparse
import gzip
import hashlib
import http.client
import json
import math
import os
import re
import ssl
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

VERSION = "1.0"
USER_AGENT = "geokeys-town-map/%s (+https://github.com/geokeys-media/geokeys-maps)" % VERSION
NOMINATIM = "https://nominatim.openstreetmap.org/search"
NOMINATIM_POLICY = "https://operations.osmfoundation.org/policies/nominatim/"
# This server invites use "in any project". The busy main server, overpass-api.de,
# strongly discourages apps like this one, so it is not used unless you choose it.
OVERPASS = "https://overpass.private.coffee/api/interpreter"
# Second server. It keeps 1 copy per continent. Each box below sits well inside
# 1 copy (south, west, north, east), so a town near an edge never comes back half empty.
MIRROR = "https://ovp.dresel.systems/%s/interpreter"
MIRROR_BOXES = [
    ("api-af", (-36, -19, 10, 52)), ("api-af", (10, -19, 31, 32)),
    ("api", (37.6, -11, 43.5, 27)), ("api", (43.5, -11, 71, 26)),
    ("api-as", (6, 61, 41, 88)), ("api-as", (20, 88, 41, 145.5)), ("api-as", (-8, 92, 20, 125)),
    ("api-na", (33, -125, 70, -52)), ("api-na", (24, -106, 33, -79)),
    ("api-sa", (-56, -80, 6, -34)), ("api-oc", (-48, 112, -12, 179)),
    # Southern and eastern Europe, Turkey, Iceland, Madeira
    ("api", (36.05, -9.6, 37.6, -1.5)), ("api", (34.6, 14, 37.6, 26.5)), ("api", (36, 27, 42, 35.5)),
    ("api", (45, 26, 71, 40)), ("api", (62.5, -25, 67.5, -13)),
    ("api", (32.3, -17.5, 33.3, -16)),
    # The Middle East, central Asia, Siberia, Bali
    ("api-as", (13, 45, 37, 61)), ("api-as", (29.6, 35.1, 33, 45)), ("api-as", (16.5, 38.8, 29.6, 45)),
    ("api-as", (41, 61, 71, 88)), ("api-as", (41, 88, 71, 179)), ("api-as", (-10.5, 105, -8, 119)),
    # Mexico, central America, the big Caribbean islands, Mauritius
    ("api-na", (18.5, -106, 24, -93)), ("api-na", (18.8, -91, 22, -86.5)),
    ("api-ca", (7.3, -91.4, 15.9, -77.9)), ("api-ca", (17.2, -85, 23.4, -68.4)),
    ("api-af", (-21.5, 55, -19, 64)),
]

KM_PER_DEG = math.pi * 6371.0088 / 180
SIZES = {"post": (1080, 1350), "story": (1080, 1920)}
FOOTER = 84
MAX_RADIUS = 25.0
EDGE = 24  # px of map drawn past the visible edge, so clipped lines never show their ends
CACHE_DAYS = 14

THEMES = {
    "veld": {
        "ground": "#F8EFDC", "urban": "#F0DEC0", "green": "#8FB04E", "beach": "#F3CC73",
        "water": "#0B7285", "building": "#D59B6A", "minor": "#A07C5C", "service": "#C6AB8A",
        "tertiary": "#6B432E", "secondary": "#E08A1E", "primary": "#DD5A1B",
        "trunk": "#C02A1D", "motorway": "#A3161F", "rail": "#2B1D16", "boundary": "#7A1F5C",
        "ink": "#2B1D16"},
    "lagoon": {
        "ground": "#F1F6F1", "urban": "#DCE8E4", "green": "#3FA46A", "beach": "#F6D27A",
        "water": "#17479E", "building": "#A9C0C6", "minor": "#6C8A9E", "service": "#A8BCC6",
        "tertiary": "#24506B", "secondary": "#F09A2B", "primary": "#EE5A4F",
        "trunk": "#D6246E", "motorway": "#B0105A", "rail": "#122B3C", "boundary": "#7B2CBF",
        "ink": "#122B3C"},
    "jacaranda": {
        "ground": "#F9F2F7", "urban": "#ECDDEE", "green": "#6FA653", "beach": "#F5D087",
        "water": "#1593A5", "building": "#CDB2D6", "minor": "#9A82AD", "service": "#C4B3CF",
        "tertiary": "#5E3A86", "secondary": "#C158B8", "primary": "#8E35B8",
        "trunk": "#5B1FA0", "motorway": "#3E1280", "rail": "#24123A", "boundary": "#E0483E",
        "ink": "#24123A"},
}
# Width in px on a map 10 km wide. Drawn in this order, big roads last.
ROADS = [("service", 0.8), ("minor", 1.5), ("tertiary", 2.8), ("secondary", 4.2),
         ("primary", 5.4), ("trunk", 6.6), ("motorway", 7.6)]
CASED = {"secondary", "primary", "trunk", "motorway"}
ROAD_KIND = {"residential": "minor", "unclassified": "minor", "living_street": "minor",
             "pedestrian": "minor", "road": "minor", "service": "service"}
for _name in ("tertiary", "secondary", "primary", "trunk", "motorway"):
    ROAD_KIND[_name] = ROAD_KIND[_name + "_link"] = _name

GREEN = {"leisure": {"park", "garden", "golf_course", "nature_reserve", "recreation_ground"},
         "landuse": {"forest", "grass", "recreation_ground", "cemetery", "meadow", "village_green"},
         "natural": {"wood", "scrub", "grassland", "heath"}}
URBAN = {"residential", "commercial", "industrial", "retail"}
WATERWAYS = {"river": 3.4, "canal": 2.4, "stream": 1.0}

PLACE_RADIUS = {"city": 6, "town": 3.5, "municipality": 6, "borough": 3, "suburb": 2,
                "village": 1.8, "quarter": 1.5, "neighbourhood": 1.2, "hamlet": 1.2,
                "isolated_dwelling": 1, "locality": 1.5, "island": 5, "islet": 1.5,
                "county": 12, "state_district": 15, "district": 10, "city_district": 3,
                "administrative": 6, "province": 25, "state": 25}


class MapError(Exception):
    """A problem to explain to the person in plain words."""


def say(text):
    print(text, file=sys.stderr)


# ---------------------------------------------------------------- internet

def cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    for folder in (Path(base) / "geokeys-town-map", Path(tempfile.gettempdir()) / "geokeys-town-map"):
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if os.access(str(folder), os.W_OK):
                return folder
        except OSError:
            pass
    raise MapError("Could not make a cache folder. Set XDG_CACHE_HOME to a folder you can write to.")


def write_whole(path, text):
    """Write to a temporary name first, so a stopped run never leaves half a file."""
    path = Path(path)
    part = path.with_name("%s.%d.part" % (path.name, os.getpid()))
    try:
        part.write_text(text, encoding="utf-8")
        os.replace(str(part), str(path))
    except OSError as err:
        raise MapError("Could not write %s: %s" % (path, err.strerror or err))


def wait_turn(folder, gap=1.1):
    """Keep place searches at least 1 second apart, also between separate runs."""
    lock, stamp = folder / "nominatim.lock", folder / "nominatim.last"
    for _ in range(300):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 20:
                    lock.rmdir()
                    continue
            except OSError:
                pass
            time.sleep(0.1)
    else:
        raise MapError("Another copy of this tool is busy searching. Try again in a minute.")
    try:
        try:
            wait = gap - (time.time() - stamp.stat().st_mtime)
        except OSError:
            wait = 0
        if wait > 0:
            time.sleep(min(wait, gap))
        stamp.write_text("")
    finally:
        lock.rmdir()


def fetch_json(url, service, body=None, timeout=60):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "gzip"}
    request = urllib.request.Request(url, data=body, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            raw = reply.read()
            if reply.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code == 429:
            raise MapError("%s says too many requests (429). Wait a few minutes, then try again." % service)
        if err.code in (502, 503, 504):
            raise MapError("%s is overloaded or timed out (%d)." % (service, err.code))
        if err.code == 403:
            raise MapError("%s refused the request (403). Your network may block it, or the "
                           "service may be limiting this tool." % service)
        raise MapError("%s answered with error %d." % (service, err.code))
    except (ValueError, EOFError):
        raise MapError("%s sent back something that is not map data. Try again later." % service)
    except (OSError, http.client.HTTPException) as err:
        reason = getattr(err, "reason", err)
        if isinstance(reason, ssl.SSLCertVerificationError):
            raise MapError("Python could not check the secure connection to %s. On a Mac with Python "
                           "from python.org, open Applications > Python and run "
                           "'Install Certificates.command'." % service)
        if isinstance(reason, TimeoutError) or "timed out" in str(reason):
            raise MapError("%s took too long to answer." % service)
        raise MapError("No connection to %s. There may be no internet here, or a firewall "
                       "or AI sandbox may be blocking it." % service)


def cached(key, days, refresh, load):
    path = cache_dir() / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:24] + ".json")
    if not refresh:
        try:
            if time.time() - path.stat().st_mtime < days * 86400:
                return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    data = load()
    try:
        write_whole(path, json.dumps(data, ensure_ascii=False))
    except MapError as err:
        say("Note: nothing was cached. %s" % err)
    return data


def geocode(query, url, refresh):
    params = urllib.parse.urlencode({"q": query, "format": "jsonv2", "limit": 5,
                                     "addressdetails": 1, "accept-language": "en"})
    full = url + ("&" if "?" in url else "?") + params

    def load():
        say("Searching for the place with Nominatim (max 1 search a second, no bulk use).")
        say("  Rules: " + NOMINATIM_POLICY)
        wait_turn(cache_dir())
        try:
            return fetch_json(full, "Nominatim", timeout=30)
        except MapError as err:
            raise MapError("The place search did not work. %s\nYou can skip the search with --lat and "
                           "--lon, or redraw a saved file with --input." % err)

    return pick_place(query, cached(full, 30, refresh, load))


def pick_place(query, results):
    if not isinstance(results, list) or not results:
        raise MapError('Could not find "%s". Check the spelling and add the country, for example '
                       '"Mthatha, South Africa".' % query)
    towns = [r for r in results if r.get("category") in ("place", "boundary")
             and r.get("addresstype") in PLACE_RADIUS]
    if not towns:
        raise MapError('"%s" matched "%s", which is not a town or area. Add the country, or give '
                       "--lat and --lon." % (query, results[0].get("display_name", "something else")))
    best = towns[0]
    address = best.get("address", {})
    name = best.get("name") or best["display_name"].split(",")[0]
    relation = None
    for r in [best] + towns:
        if r.get("osm_type") == "relation" and r.get("name") == best.get("name") \
                and r.get("category") == "boundary" \
                and distance_km(float(r["lat"]), float(r["lon"]),
                                float(best["lat"]), float(best["lon"])) < 30:
            relation = int(r["osm_id"])
            break
    parts = []
    for part in (address.get("state") or address.get("province"), address.get("country")):
        if part and part != name and part not in parts:
            parts.append(part)
    say("Found: " + best["display_name"])
    others = [r["display_name"] for r in towns[1:] if distance_km(
        float(r["lat"]), float(r["lon"]), float(best["lat"]), float(best["lon"])) > 30]
    if others:
        say("  Other matches: " + " | ".join(others[:3]))
        say("  If the wrong one was picked, add the province or country.")
    return {"title": name, "subtitle": ", ".join(parts), "lat": float(best["lat"]),
            "lon": float(best["lon"]), "radius": float(PLACE_RADIUS[best["addresstype"]]),
            "relation": relation}


def distance_km(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    h = (math.sin((b - a) / 2) ** 2
         + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0088 * math.asin(min(1, math.sqrt(h)))


def map_box(lat, lon, radius):
    """Area to download: south, west, north, east. Tall enough for every poster size."""
    dlat = radius * 1.92 / KM_PER_DEG
    dlon = radius * 1.06 / (KM_PER_DEG * math.cos(math.radians(lat)))
    return (round(lat - dlat, 6), round(lon - dlon, 6), round(lat + dlat, 6), round(lon + dlon, 6))


def build_query(place, buildings):
    radius, box = place["radius"], map_box(place["lat"], place["lon"], place["radius"])
    roads = "motorway|trunk|primary|secondary|tertiary"
    roads = "(%s)(_link)?" % roads
    if radius <= 12:
        roads += "|residential|unclassified|living_street|pedestrian|road"
    if radius <= 3:
        roads += "|service"
    streams = "river|canal|stream" if radius <= 8 else "river|canal"
    green = ['wr["%s"~"^(%s)$"];' % (k, "|".join(sorted(v))) for k, v in sorted(GREEN.items())]
    lines = [
        "[out:json][timeout:90][maxsize:536870912][bbox:%s,%s,%s,%s];" % box,
        # This line stores the title and centre in the reply, so a saved file explains itself.
        "make town_map title=%s,subtitle=%s,lat=%s,lon=%s,radius=%s,box=%s,buildings=%s;out;" % tuple(
            json.dumps(str(v), ensure_ascii=False) for v in (
                place["title"], place["subtitle"], place["lat"], place["lon"], radius,
                ",".join(map(str, box)), "yes" if buildings else "no")),
        "(",
        'way["highway"~"^(%s)$"];' % roads,
        'way["railway"~"^(rail|light_rail|narrow_gauge)$"];',
        'way["waterway"~"^(%s)$"];' % streams,
        'way["natural"="coastline"];',
        'wr["natural"~"^(water|beach)$"];', 'wr["waterway"~"^(riverbank|dock)$"];',
        'wr["landuse"="reservoir"];',
        'wr["landuse"~"^(%s)$"];' % "|".join(sorted(URBAN)),
    ] + green
    if radius <= 8:
        lines.append('way["man_made"~"^(pier|breakwater)$"];')
    if buildings:
        lines.append('wr["building"];')
    lines.append(");out geom;")
    if place.get("relation"):
        lines.append("relation(%d);out geom;" % place["relation"])
    return "\n".join(lines)


def overpass_servers(place, chosen):
    if chosen:
        return [chosen]
    servers = [OVERPASS]
    s, w, n, e = map_box(place["lat"], place["lon"], place["radius"])
    for name, (bs, bw, bn, be) in MIRROR_BOXES:
        if bs <= s and bw <= w and n <= bn and e <= be:
            servers.append(MIRROR % name)
            break
    return servers


def check_reply(data):
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise MapError("The map data server sent back something that is not map data.")
    remark = str(data.get("remark", ""))
    if "error" in remark.lower():
        raise MapError("The map data server ran out of time or memory, so the data is incomplete. "
                       "Try a smaller --radius.")
    if not any(el.get("type") in ("way", "relation") for el in data["elements"]):
        raise MapError("The map data came back empty. Check the location, or try a larger --radius.")
    return data


def fetch_map(place, buildings, chosen, refresh):
    query = build_query(place, buildings)

    def load():
        problems = []
        for url in overpass_servers(place, chosen):
            host = urllib.parse.urlparse(url).netloc or url
            say("Downloading map data from %s. This can take a minute or 2." % host)
            try:
                body = urllib.parse.urlencode({"data": query}).encode("utf-8")
                return check_reply(fetch_json(url, host, body, timeout=120))
            except MapError as err:
                say("  " + str(err))
                problems.append(str(err))
        if all(p.startswith("No connection") for p in problems):
            raise MapError("No internet connection to the map data servers. On another computer, run this "
                           "tool there, then use the saved .geojson here with --input. Or run "
                           "--print-query for steps you can do in a web browser.")
        raise MapError("The map data servers could not help right now. Wait a few minutes and try "
                       "again, or use a smaller --radius. You can name another server with --overpass.")

    return cached("overpass " + query, CACHE_DAYS, refresh, load)


# ---------------------------------------------------------------- shapes

def assemble_rings(ways):
    """Join way pieces end to end into closed rings. None if any piece is left open."""
    pieces = [list(w) for w in ways if len(w) > 1]
    rings, ends = [], {}
    open_pieces = {}
    for i, p in enumerate(pieces):
        if p[0] == p[-1]:
            if len(p) >= 4:
                rings.append(p)
            continue
        open_pieces[i] = p
        ends.setdefault(p[0], []).append(i)
        ends.setdefault(p[-1], []).append(i)
    while open_pieces:
        i, ring = open_pieces.popitem()
        while ring[0] != ring[-1]:
            nxt = next((j for j in ends.get(ring[-1], ()) if j in open_pieces), None)
            if nxt is None:
                return None
            p = open_pieces.pop(nxt)
            ring += p[1:] if p[0] == ring[-1] else p[-2::-1]
        if len(ring) >= 4:
            rings.append(ring)
    return rings or None


def signed_area(ring):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2


def inside(point, ring):
    x, y = point
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def ring_in_ring(small, big):
    """Vote over several edge midpoints, because rings may touch at a few nodes."""
    if abs(signed_area(small)) >= abs(signed_area(big)):
        return False
    step = max(1, (len(small) - 1) // 7)
    mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(small, small[1:])][::step]
    return sum(inside(m, big) for m in mids) * 2 > len(mids)


def group_rings(rings):
    """Sort rings into polygons: [outer, hole, hole...]. Uses position, not the role tags."""
    parents = [[j for j, big in enumerate(rings) if j != i and ring_in_ring(r, big)]
               for i, r in enumerate(rings)]
    polygons = {i: [r] for i, r in enumerate(rings) if len(parents[i]) % 2 == 0}
    for i, r in enumerate(rings):
        if len(parents[i]) % 2:
            home = [j for j in parents[i] if j in polygons]
            if home:
                polygons[min(home, key=lambda j: abs(signed_area(rings[j])))].append(r)
    return list(polygons.values())


def classify(tags, is_area):
    """Return (layer, kind) for an OpenStreetMap object, or None to leave it out."""
    get = tags.get
    if get("natural") == "coastline":
        return ("coastline", "coastline")
    if is_area:
        if get("building") not in (None, "no"):
            return ("building", "building")
        hidden = get("covered") == "yes" or get("location") == "underground"
        if (get("natural") == "water" or get("waterway") in ("riverbank", "dock")
                or get("landuse") == "reservoir"):
            return None if hidden else ("water", get("water") or "water")
        if get("natural") == "beach":
            return ("beach", "beach")
        if get("man_made") in ("pier", "breakwater"):
            return ("pier", get("man_made"))
        for key, values in GREEN.items():
            if get(key) in values:
                return ("green", get(key))
        if get("landuse") in URBAN:
            return ("urban", get("landuse"))
    if get("highway") in ROAD_KIND and get("area") != "yes":
        return ("road", ROAD_KIND[get("highway")])
    if get("railway") in ("rail", "light_rail", "narrow_gauge"):
        return ("rail", get("railway"))
    if get("waterway") in WATERWAYS:
        return ("waterway", get("waterway"))
    if get("man_made") in ("pier", "breakwater"):
        return ("pier", get("man_made"))
    return None


def points(geometry):
    if not geometry or any(p is None for p in geometry):
        return None
    return [(p["lon"], p["lat"]) for p in geometry]


def to_features(data, relation=None, buildings=True):
    """Turn an Overpass reply into GeoJSON features. Broken shapes are counted and left out."""
    features, seen, broken = [], set(), 0

    def add(el, layer, kind, geometry):
        features.append({"type": "Feature", "geometry": geometry, "properties": {
            "layer": layer, "kind": kind, "osm_id": "%s/%s" % (el["type"], el["id"]),
            "tags": el.get("tags", {})}})

    for el in data["elements"]:
        if el.get("type") not in ("way", "relation"):
            continue
        tags, key = el.get("tags", {}), (el["type"], el["id"])
        if el["type"] == "relation" and el["id"] == relation:
            lines = [points(m.get("geometry")) for m in el.get("members", [])
                     if m.get("type") == "way" and m.get("role") in ("outer", "inner", "")]
            lines = [l for l in lines if l and len(l) > 1]
            if lines:
                add(el, "boundary", "boundary", {"type": "MultiLineString", "coordinates": lines})
        if key in seen:
            continue
        seen.add(key)
        if el["type"] == "way":
            line = points(el.get("geometry"))
            closed = bool(line) and len(line) > 3 and line[0] == line[-1]
            found = classify(tags, closed)
            if not found or found[0] == "building" and not buildings:
                continue
            if not line or len(line) < 2:
                broken += 1
                continue
            if closed and found[0] in ("building", "water", "beach", "pier", "green", "urban"):
                add(el, found[0], found[1], {"type": "Polygon", "coordinates": [line]})
            else:
                add(el, found[0], found[1], {"type": "LineString", "coordinates": line})
        elif tags.get("type") == "multipolygon" or tags.get("type") == "boundary":
            found = classify(tags, True)
            if (not found or found[0] in ("coastline", "road", "rail", "waterway")
                    or found[0] == "building" and not buildings):
                continue
            ways = [points(m.get("geometry")) for m in el.get("members", []) if m.get("type") == "way"]
            rings = assemble_rings(ways) if ways and all(ways) else None
            if not rings:
                broken += 1
                continue
            add(el, found[0], found[1],
                {"type": "MultiPolygon", "coordinates": group_rings(rings)})
    return features, broken


def project(lon, lat, view):
    """Degrees to poster px. East-west is squeezed by the latitude, so shapes keep their form."""
    x = (lon - view["lon"]) * KM_PER_DEG * math.cos(math.radians(view["lat"])) * view["scale"]
    y = (lat - view["lat"]) * KM_PER_DEG * view["scale"]
    return (view["cx"] + x, view["cy"] - y)


def clip_line(line, box):
    """Cut a line to a rectangle. Returns the pieces inside."""
    x0, y0, x1, y1 = box
    out, piece = [], []
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy, t0, t1 = bx - ax, by - ay, 0.0, 1.0
        keep = True
        for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
            if p == 0:
                keep = keep and q >= 0
            elif p < 0:
                t0 = max(t0, q / p)
            else:
                t1 = min(t1, q / p)
        if not keep or t0 >= t1:
            if len(piece) > 1:
                out.append(piece)
            piece = []
            continue
        start = (ax, ay) if t0 == 0 else (ax + t0 * dx, ay + t0 * dy)
        end = (bx, by) if t1 == 1 else (ax + t1 * dx, ay + t1 * dy)
        if t0 > 0 or not piece:
            if len(piece) > 1:
                out.append(piece)
            piece = [start]
        piece.append(end)
        if t1 < 1:
            out.append(piece)
            piece = []
    if len(piece) > 1:
        out.append(piece)
    return out


def clip_ring(ring, box):
    """Cut a closed shape to a rectangle (Sutherland-Hodgman)."""
    pts = ring[:-1] if ring[0] == ring[-1] else list(ring)
    for axis, limit, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        out = []
        for i, b in enumerate(pts):
            a = pts[i - 1]
            ina, inb = (a[axis] - limit) * sign >= 0, (b[axis] - limit) * sign >= 0
            if ina != inb:
                t = (limit - a[axis]) / (b[axis] - a[axis])
                cut = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
                cut[axis] = limit
                out.append(tuple(cut))
            if inb:
                out.append(b)
        pts = out
        if not pts:
            return []
    return pts + pts[:1]


def sea_rings(coast, box):
    """Build the sea from coastlines, given in px (y points down).

    OpenStreetMap draws coastlines with land on the left and water on the right.
    Returns rings to fill with the even-odd rule, [] for no coast here, or None
    when the coastline is broken and the sea cannot be known.
    """
    x0, y0, x1, y1 = box
    lines = [list(l) for l in coast if len(l) > 1]
    starts = {}
    for i, l in enumerate(lines):
        starts.setdefault(l[0], []).append(i)
    # Join pieces head to tail. Direction matters, so pieces are never turned around.
    used, joined = set(), []
    tails = {l[-1] for l in lines}
    order = sorted(range(len(lines)), key=lambda i: lines[i][0] in tails)
    for i in order:
        if i in used:
            continue
        used.add(i)
        line = lines[i]
        while line[0] != line[-1]:
            nxt = next((j for j in starts.get(line[-1], ()) if j not in used), None)
            if nxt is None:
                break
            used.add(nxt)
            line = line + lines[nxt][1:]
        joined.append(line)

    def is_in(p):
        return x0 < p[0] < x1 and y0 < p[1] < y1

    rings, cuts = [], []
    for line in joined:
        closed = line[0] == line[-1]
        if closed and all(is_in(p) for p in line):
            rings.append(line)
            continue
        if closed:  # start outside, so no piece begins in the middle of the map
            k = next(i for i, p in enumerate(line) if not is_in(p))
            line = line[k:] + line[1:k + 1]
        elif is_in(line[0]) or is_in(line[-1]):
            return None
        cuts += clip_line(line, box)
    if not rings and not cuts:
        return []

    w, h = x1 - x0, y1 - y0

    def along(p):
        """Distance around the border, clockwise on the page from the top left."""
        d = [(abs(p[1] - y0), p[0] - x0), (abs(p[0] - x1), w + p[1] - y0),
             (abs(p[1] - y1), w + h + x1 - p[0]), (abs(p[0] - x0), 2 * w + h + y1 - p[1])]
        return min(d)[1]

    total = 2 * (w + h)
    corners = [(0, (x0, y0)), (w, (x1, y0)), (w + h, (x1, y1)), (2 * w + h, (x0, y1))]
    entry = [along(c[0]) for c in cuts]
    left = set(range(len(cuts)))
    while left:
        first = i = min(left)
        ring = []
        while True:
            left.discard(i)
            ring += cuts[i]
            here = along(cuts[i][-1])
            # Water is on the right, so walk the border clockwise to the next coast that enters.
            nxt = min(list(left) + [first], key=lambda j: (entry[j] - here) % total)
            gap = (entry[nxt] - here) % total
            ring += [c for d, c in sorted(((d - here) % total, c) for d, c in corners) if d < gap]
            if nxt == first:
                break
            i = nxt
        rings.append(ring + ring[:1])
    if not cuts:
        # Only whole rings. On the page (y down) an island runs anticlockwise: area below 0.
        biggest = max(rings, key=lambda r: abs(signed_area(r)))
        if signed_area(biggest) < 0:
            rings.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])
    return rings


def simplify(line, tolerance):
    """Drop points that move the line by less than the tolerance (Douglas-Peucker)."""
    if len(line) < 3:
        return line
    keep, stack = {0, len(line) - 1}, [(0, len(line) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = line[a], line[b]
        dx, dy = bx - ax, by - ay
        size, worst, at = dx * dx + dy * dy, tolerance * tolerance, None
        for i in range(a + 1, b):
            px, py = line[i][0] - ax, line[i][1] - ay
            t = max(0, min(1, (px * dx + py * dy) / size)) if size else 0
            d = (px - t * dx) ** 2 + (py - t * dy) ** 2
            if d > worst:
                worst, at = d, i
        if at:
            keep.add(at)
            stack += [(a, at), (at, b)]
    return [line[i] for i in sorted(keep)]


def path_data(line, closed=False):
    """Compact SVG path, 1 decimal, relative steps."""
    pts = [(round(x * 10), round(y * 10)) for x, y in line]
    if closed and pts[0] == pts[-1]:
        pts = pts[:-1]
    out = ["M%s %s" % (tenth(pts[0][0]), tenth(pts[0][1]))]
    steps = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        if (ax, ay) != (bx, by):
            steps.append("%s %s" % (tenth(bx - ax), tenth(by - ay)))
    if len(steps) < (2 if closed else 1):
        return ""
    return out[0] + "l" + " ".join(steps).replace(" -", "-") + ("z" if closed else "")


def tenth(n):
    whole, part = divmod(abs(n), 10)
    text = ("%d.%d" % (whole, part)) if part else str(whole)
    return "-" + text if n < 0 else text


# ---------------------------------------------------------------- lettering

FONT_STACK = "'Bebas Neue','Arial Narrow',Impact,sans-serif"
_glyphs = None


def glyphs():
    """Letter shapes, stored beside this file. Without them the poster uses a system font."""
    global _glyphs
    if _glyphs is None:
        try:
            path = Path(__file__).resolve().with_name("bebas_neue_glyphs.json")
            _glyphs = json.loads(path.read_text(encoding="utf-8"))["glyphs"]
        except (OSError, ValueError, KeyError, NameError):
            _glyphs = {}
    return _glyphs


def clean(text):
    """Remove control characters that would break the SVG, and tidy the spaces."""
    text = "".join(c if unicodedata.category(c) not in ("Cc", "Cs", "Cn") else " " for c in str(text))
    return re.sub(r"\s+", " ", text).strip()


def text_width(text, size):
    table = glyphs()
    total = 0
    for c in text:
        if c in table:
            total += table[c][0]
        else:
            total += 800 if unicodedata.east_asian_width(c) in "WF" else 480
    return total * size / 1000


def lettering(text, x, y, size, colour):
    """Text at a baseline. Drawn as outlines when every letter is known, so it looks the same anywhere."""
    table = glyphs()
    if all(c in table for c in text):
        out, at = [], 0
        for c in text:
            if table[c][1]:
                out.append('<path transform="translate(%d)" d="%s"/>' % (at, table[c][1]))
            at += table[c][0]
        return '<g fill="%s" transform="translate(%.1f %.1f) scale(%.4f)">%s</g>' % (
            colour, x, y, size / 1000, "".join(out))
    # System fonts stand taller than Bebas Neue, so they are set smaller to stay inside the box.
    return ('<text x="%.1f" y="%.1f" font-family="%s" font-size="%.1f" fill="%s" textLength="%.1f" '
            'lengthAdjust="spacingAndGlyphs">%s</text>') % (
                x, y - size * 0.03, FONT_STACK, size * 0.8, colour, text_width(text, size), escape(text))


def plate(text, x, y, size, pad, right=False):
    """White capitals on a tight black box. y is the top of the box. Returns svg and height."""
    height = size * 0.7 + 2 * pad
    width = text_width(text, size) + 2 * pad
    if right:
        x -= width
    return ('<g role="img" aria-label="%s"><rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#000"/>'
            % (escape(text), x, y, width, height)
            + lettering(text, x + pad, y + pad + size * 0.7, size, "#fff") + "</g>"), height


def wrap_title(text, room, big, small):
    """Largest size that fits on 1 line. Long names go to 2 lines when that reads better."""
    def fit(lines):
        return min([big] + [big * room / text_width(l, big) for l in lines])
    one = fit([text])
    words = text.split(" ")
    if one < big * 0.62 and len(words) > 1:
        split = min(range(1, len(words)), key=lambda i: max(
            text_width(" ".join(words[:i]), 10), text_width(" ".join(words[i:]), 10)))
        lines = [" ".join(words[:split]), " ".join(words[split:])]
        if fit(lines) > one:
            return lines, max(small, fit(lines))
    return [text], max(small, one)


# ---------------------------------------------------------------- poster

def make_view(meta, size):
    width, height = SIZES[size]
    bottom = height - FOOTER
    return {"lat": meta["lat"], "lon": meta["lon"], "width": width, "height": height,
            "bottom": bottom, "cx": width / 2, "cy": bottom * (0.54 if size == "story" else 0.46),
            "scale": width / 2 / meta["radius"], "size": size,
            "box": (-EDGE, -EDGE, width + EDGE, bottom + EDGE)}


def coordinates_text(lat, lon):
    return "%.2f° %s  %.2f° %s" % (abs(lat), "S" if lat < 0 else "N", abs(lon), "W" if lon < 0 else "E")


def lines_of(geometry):
    kind, c = geometry["type"], geometry["coordinates"]
    return [c] if kind == "LineString" else c if kind == "MultiLineString" else []


def polygons_of(geometry):
    kind, c = geometry["type"], geometry["coordinates"]
    return [c] if kind == "Polygon" else c if kind == "MultiPolygon" else []


def render(features, meta, theme_name="veld", size="post"):
    """Return (svg text, list of notes about things left out)."""
    theme, view, notes = THEMES[theme_name], make_view(meta, size), []
    box = view["box"]
    zoom = max(0.55, min(1.5, (5 / meta["radius"]) ** 0.5))
    areas = {k: [] for k in ("urban", "green", "beach", "water", "building", "pier")}
    strokes, coast, boundary_seen, has_boundary = {}, [], False, False

    def flat(line):
        return [project(lon, lat, view) for lon, lat in line]

    for f in features:
        layer, kind = f["properties"]["layer"], f["properties"]["kind"]
        tags = f["properties"].get("tags") or {}
        geometry = f["geometry"]
        if layer in areas and geometry["type"] in ("Polygon", "MultiPolygon"):
            data = ""
            for polygon in polygons_of(geometry):
                for ring in polygon:
                    cut = clip_ring(flat(ring), box)
                    if len(cut) > 3 and abs(signed_area(cut)) > 0.4:
                        data += path_data(simplify(cut, 0.25), closed=True)
            if data:
                areas[layer].append(data)
            continue
        if layer == "coastline":
            coast += [flat(l) for l in lines_of(geometry)]
            continue
        tunnel = tags.get("tunnel") not in (None, "no")
        if layer == "waterway" and tunnel or layer == "rail" and (tunnel or tags.get("service")):
            continue
        has_boundary = has_boundary or layer == "boundary"
        if layer == "road" and str(tags.get("highway", "")).endswith("_link"):
            kind += "_link"
        key = (layer, kind, tunnel)
        for line in lines_of(geometry):
            for piece in clip_line(flat(line), box):
                strokes.setdefault(key, []).append(path_data(simplify(piece, 0.3)))
                if layer == "boundary":
                    boundary_seen = boundary_seen or any(
                        0 < x < view["width"] and 0 < y < view["bottom"] for x, y in piece)

    sea = sea_rings(coast, box)
    if sea is None:
        notes.append("The coastline in this data is broken, so the sea is left out.")
    elif sea:
        spots = [p for f in features if f["properties"]["layer"] == "road"
                 and (f["properties"].get("tags") or {}).get("bridge") in (None, "no")
                 for l in lines_of(f["geometry"]) for p in flat(l[::4])
                 if 0 < p[0] < view["width"] and 0 < p[1] < view["bottom"]]
        spots = spots[::max(1, len(spots) // 400)]
        wet = sum(sum(inside(p, r) for r in sea) % 2 for p in spots)
        if spots and wet > len(spots) * 0.15:
            sea = None
            notes.append("The sea came out covering streets, so it is left out.")
    if has_boundary and not boundary_seen:
        notes.append("The boundary is outside this view. Use a larger --radius to see it.")
    if not any(k[0] == "road" for k in strokes):
        notes.append("There are no roads in this view. Check the location and --radius.")

    def group(name, items, style, colour):
        items = [i for i in items if i]
        # The thin line in the same colour closes hairline gaps between touching shapes.
        seam = ' stroke="%s" stroke-width="0.7"' % colour if name in ("water", "green", "urban") else ""
        return ['<g id="%s" fill="%s"%s%s>' % (name, colour, style, seam)
                + "".join('<path d="%s"/>' % d for d in items) + "</g>"] if items else []

    def stroke(items, colour, width, extra=""):
        data = "".join(items)
        return ['<path d="%s" stroke="%s" stroke-width="%.2f"%s/>' % (data, colour, width, extra)] \
            if data else []

    odd = ' fill-rule="evenodd"'
    out = group("urban", areas["urban"], odd, theme["urban"])
    out += group("green", areas["green"], odd, theme["green"])
    if sea:
        data = "".join(path_data(simplify(r, 0.25), closed=True) for r in sea)
        out.append('<path id="sea" fill="%s" fill-rule="evenodd" d="%s"/>' % (theme["water"], data))
    out += group("beach", areas["beach"], odd, theme["beach"])
    out += group("water", areas["water"], odd, theme["water"])
    out.append('<g id="lines" fill="none" stroke-linecap="round" stroke-linejoin="round">')
    for kind, width in WATERWAYS.items():
        out += stroke(strokes.get(("waterway", kind, False), []), theme["water"], width * zoom)
    out.append("</g>")
    out += group("piers", areas["pier"], odd, theme["ground"])
    out += group("buildings", areas["building"], odd, theme["building"])
    out.append('<g id="roads" fill="none" stroke-linecap="round" stroke-linejoin="round">')
    for kind in ("pier", "breakwater"):
        out += stroke(strokes.get(("pier", kind, False), []), theme["ground"], 2.4 * zoom)
    roads = [(name, name, width) for name, width in ROADS]
    # Slip roads are thinner, so junctions do not turn into blobs.
    roads += [(name + "_link", name, width * 0.5) for name, width in ROADS if name in CASED]
    roads.sort(key=lambda r: r[2])
    for kind, colour, width in roads:
        width *= zoom
        under = strokes.get(("road", kind, True), [])
        out += stroke(under, theme[colour], width * 0.6, ' opacity="0.45" stroke-dasharray="%.1f %.1f"'
                      % (width * 1.5, width * 1.5))
    for kind, colour, width in roads:
        width *= zoom
        over = strokes.get(("road", kind, False), [])
        if colour in CASED:
            out += stroke(over, theme["ground"], width + 2.6 * min(1, zoom))
    for kind, colour, width in roads:
        out += stroke(strokes.get(("road", kind, False), []), theme[colour], width * zoom)
    rails = [d for k, v in strokes.items() if k[0] == "rail" for d in v]
    out += stroke(rails, theme["rail"], 3.0 * zoom, ' stroke-linecap="butt"')
    out += stroke(rails, theme["ground"], 1.5 * zoom,
                  ' stroke-linecap="butt" stroke-dasharray="%.1f %.1f"' % (7 * zoom, 7 * zoom))
    edges = [d for k, v in strokes.items() if k[0] == "boundary" for d in v]
    out += stroke(edges, theme["boundary"], 3.4, ' stroke-dasharray="14 7 3 7"')
    out.append("</g>")

    title = clean(meta.get("title")) or coordinates_text(meta["lat"], meta["lon"])
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">' % (
        view["width"], view["height"], view["width"], view["height"]),
        "<title>%s</title>" % escape(title + " map"),
        "<desc>Map data © OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright. "
        "Made with GeoKeys open maps.</desc>",
        '<defs><clipPath id="window"><rect width="%d" height="%d"/></clipPath></defs>' % (
            view["width"], view["bottom"]),
        '<rect width="%d" height="%d" fill="%s"/>' % (view["width"], view["height"], theme["ground"]),
        '<g clip-path="url(#window)">'] + out + ["</g>"]
    svg += title_block(title, meta, view) + scale_bar(meta, view) + footer(theme, view)
    return "\n".join(svg + ["</svg>", ""]), notes


def title_block(title, meta, view):
    margin, pad = 48, 18
    lines, size = wrap_title(title.upper(), view["width"] - 2 * margin - 2 * pad, 190, 40)
    pad = max(10, size * 0.1)
    under = [t for t in (clean(meta.get("subtitle") or "").upper(),
                         coordinates_text(meta["lat"], meta["lon"])) if t and t != title]
    small = 40
    while small > 22 and under and max(text_width(t, small) for t in under) > view["width"] * 0.6:
        small -= 2
    # The title stands low on a post. On a story it stands high, clear of the app buttons.
    # The space under the title is never less than the scale bar needs.
    height = len(lines) * (size * 0.7 + 2 * pad) + max(67, len(under) * (small * 0.7 + 20))
    y = 210 if view["size"] == "story" else view["bottom"] - 48 - height
    out = []
    for text, big, space in [(l, size, pad) for l in lines] + [(t, small, 10) for t in under]:
        art, h = plate(text, margin, y, big, space)
        out.append(art)
        y += h
    return out


def scale_bar(meta, view):
    room = 200 / view["scale"]
    km = max([s for s in (0.1, 0.2, 0.5, 1, 2, 5, 10) if s <= room] or [0.1])
    text = "%g KM" % km if km >= 1 else "%d M" % (km * 1000)
    width, right, base = km * view["scale"], view["width"] - 48, view["bottom"] - 48
    art, h = plate(text, right, base - 10 - 41, 30, 10, right=True)
    return [art, '<rect id="scale-bar" x="%.1f" y="%.1f" width="%.1f" height="10" fill="#000"/>' % (
        right - width, base - 10, width)]


def footer(theme, view):
    y = view["bottom"]
    style = 'font-family="Helvetica Neue,Helvetica,Arial,sans-serif" fill="%s"' % theme["ink"]
    return ['<rect y="%d" width="%d" height="%d" fill="%s"/>' % (y, view["width"], FOOTER, theme["ground"]),
            '<text x="48" y="%d" font-size="23" font-weight="700" %s>© OpenStreetMap contributors'
            '<tspan font-weight="400" font-size="19" dx="12">openstreetmap.org/copyright</tspan></text>'
            % (y + 50, style),
            '<text x="%d" y="%d" font-size="23" font-weight="700" text-anchor="end" %s>'
            "Made with GeoKeys open maps</text>" % (view["width"] - 48, y + 50, style)]


# ---------------------------------------------------------------- files

def read_input(path):
    """Read a saved .geojson from this tool, or a raw Overpass reply. 

    Returns (features, meta, broken). broken is None for a .geojson, which was already checked.
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise MapError("There is no file at %s." % path)
    except (OSError, ValueError):
        raise MapError("%s is not a map data file this tool can read." % path)
    if not isinstance(data, dict):
        raise MapError("%s is not a map data file this tool can read." % path)
    try:
        if data.get("type") == "FeatureCollection" and isinstance(data.get("town_map"), dict):
            features = data["features"]
            for f in features:
                f["properties"]["layer"], f["properties"]["kind"], f["geometry"]["type"]
                # Lists become pairs again, so line ends can be compared.
                f["geometry"]["coordinates"] = pairs(f["geometry"]["coordinates"])
            return features, check_meta(dict(data["town_map"])), None
        if "elements" in data:
            check_reply(data)
            meta = next((dict(el["tags"]) for el in data["elements"] if el.get("type") == "town_map"), {})
            for key in ("lat", "lon", "radius"):
                if key in meta:
                    meta[key] = float(meta[key])
            if "box" in meta:
                meta["box"] = [float(v) for v in meta["box"].split(",")]
            relation = next((el["id"] for el in reversed(data["elements"])
                             if el.get("type") == "relation"
                             and el.get("tags", {}).get("boundary") == "administrative"), None)
            features, broken = to_features(data, relation, meta.get("buildings") != "no")
            return features, check_meta(meta), broken
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, RecursionError):
        raise MapError("%s is damaged or was made by something else." % path)
    raise MapError("%s has no map data from this tool. Use the .geojson it saved, or the raw JSON "
                   "from the --print-query steps." % path)


def number(value):
    """A real, finite number, or ValueError. true, "3" and NaN are not numbers here."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("not a number")
    return float(value)


def check_meta(meta):
    for key in ("lat", "lon", "radius"):
        if key in meta:
            meta[key] = number(meta[key])
    if "box" in meta:
        if not isinstance(meta["box"], (list, tuple)) or len(meta["box"]) != 4:
            raise ValueError("bad box")
        meta["box"] = [number(v) for v in meta["box"]]
    for key in ("title", "subtitle"):
        if key in meta and not isinstance(meta[key], str):
            raise ValueError("bad text")
    return meta


def pairs(value):
    if value and isinstance(value[0], (int, float)):
        return (number(value[0]), number(value[1]))
    return [pairs(v) for v in value]


def to_geojson(features, meta):
    keep = {k: meta[k] for k in ("title", "subtitle", "lat", "lon", "radius", "box", "theme", "size") if k in meta}
    return json.dumps({
        "type": "FeatureCollection",
        "attribution": "© OpenStreetMap contributors",
        "licence": "Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/",
        "copyright": "https://www.openstreetmap.org/copyright",
        "town_map": keep, "features": features}, ensure_ascii=False, separators=(",", ":"))


def check_place(lat, lon, radius):
    for value in (lat, lon, radius):
        if not math.isfinite(value):
            raise MapError("--lat, --lon and --radius must be ordinary numbers.")
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise MapError("--lat must be from -90 to 90 and --lon from -180 to 180.")
    if not 0.3 <= radius <= MAX_RADIUS:
        raise MapError("--radius must be from 0.3 to %g km. Bigger areas are too heavy for the free "
                       "map servers." % MAX_RADIUS)
    south, west, north, east = map_box(max(-89, min(89, lat)), lon, radius)
    if south < -80 or north > 84:
        raise MapError("This tool does not draw places this close to the poles.")
    if west < -180 or east > 180:
        raise MapError("This area crosses the 180 degree line in the Pacific, which this tool cannot draw yet.")


def check_cover(meta):
    """A saved file only covers 1 area. Never draw the rest as if it were empty land."""
    if "box" not in meta:
        say("Note: this file does not say which area it covers, so check the edges of the map.")
        return
    s, w, n, e = meta["box"]
    ws, ww, wn, we = map_box(meta["lat"], meta["lon"], meta["radius"])
    if ws < s - 1e-5 or ww < w - 1e-5 or wn > n + 1e-5 or we > e + 1e-5:
        raise MapError("The saved file does not cover that whole area. Use a smaller --radius, or "
                       "download the area again.")


def slug(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:60] or "town-map"


def parse_args(argv):
    p = argparse.ArgumentParser(
        prog="town_map.py", description="Draw a poster map of any town in the world.",
        epilog="Place search uses the public Nominatim service: max 1 search a second, no bulk "
               "searching. Rules: %s" % NOMINATIM_POLICY)
    p.add_argument("place", nargs="?", help='town and country, for example "Mthatha, South Africa"')
    p.add_argument("--radius", type=float, metavar="KM", help="km from the centre to the left and right edge")
    p.add_argument("--lat", type=float, help="centre latitude (skips the place search)")
    p.add_argument("--lon", type=float, help="centre longitude (skips the place search)")
    p.add_argument("--title", help="big text on the poster")
    p.add_argument("--subtitle", help="small text under the title")
    p.add_argument("--theme", choices=sorted(THEMES),
                   help="colours: veld if you do not choose, or the saved ones with --input")
    p.add_argument("--size", choices=sorted(SIZES),
                   help="post is 1080x1350, story is 1080x1920")
    p.add_argument("--buildings", choices=("auto", "yes", "no"), default="auto",
                   help="auto draws buildings when the radius is 2 km or less")
    p.add_argument("--out", metavar="FILE.svg", help="where to save the poster")
    p.add_argument("--input", metavar="FILE", help="redraw from a saved file, no internet needed")
    p.add_argument("--print-query", action="store_true",
                   help="print steps to get the data in a web browser, needs --lat and --lon")
    p.add_argument("--refresh", action="store_true", help="download again, ignore the cache")
    p.add_argument("--nominatim", metavar="URL", default=os.environ.get("TOWN_MAP_NOMINATIM") or NOMINATIM,
                   help="use another place search server")
    p.add_argument("--overpass", metavar="URL", default=os.environ.get("TOWN_MAP_OVERPASS"),
                   help="use another map data server")
    args = p.parse_args(argv)
    if (args.lat is None) != (args.lon is None):
        p.error("give both --lat and --lon")
    if not args.input and args.lat is None and not (args.place or "").strip():
        p.error('name a town, for example: python3 town_map.py "Mthatha, South Africa"')
    if args.print_query and args.lat is None:
        p.error("--print-query needs --lat and --lon")
    if args.buildings == "yes" and (args.radius or 0) > 4:
        p.error("buildings need a --radius of 4 km or less")
    return args


def run(argv=None):
    args = parse_args(argv)
    broken = 0
    if args.input:
        features, meta, broken = read_input(args.input)
        if args.lat is not None:
            meta.update(lat=args.lat, lon=args.lon)
        if "lat" not in meta:
            raise MapError("This file does not say where its centre is. Add --lat, --lon and --radius.")
        meta["radius"] = args.radius or meta.get("radius") or 3.0
        check_place(meta["lat"], meta["lon"], meta["radius"])
        check_cover(meta)
        if args.buildings == "no":
            features = [f for f in features if f["properties"]["layer"] != "building"]
    else:
        if args.lat is not None:
            meta = {"title": args.place or "", "subtitle": "", "lat": args.lat, "lon": args.lon,
                    "radius": 3.0, "relation": None}
        else:
            meta = geocode(args.place.strip(), args.nominatim, args.refresh)
        if args.radius is not None:
            meta["radius"] = args.radius
    for key in ("title", "subtitle"):
        if getattr(args, key) is not None:
            meta[key] = getattr(args, key)
        meta[key] = clean(meta.get(key) or "")
    if not args.input:
        check_place(meta["lat"], meta["lon"], meta["radius"])
        buildings = args.buildings == "yes" or args.buildings == "auto" and meta["radius"] <= 2
        if buildings and meta["radius"] > 4:
            raise MapError("Buildings need a --radius of 4 km or less.")
        if args.print_query:
            say("1. Open https://turbo.overpass.private.coffee in a web browser.\n"
                "   If it is busy, open https://ovp.dresel.systems/turbo/ and pick the server for\n"
                "   your continent under Settings.\n"
                "2. Paste the query below over what is there. Press Run.\n"
                "3. Open the Data tab, copy everything, save it as town.json.\n"
                "4. Run: python3 town_map.py --input town.json\n")
            print(build_query(meta, buildings))
            return 0
        data = fetch_map(meta, buildings, args.overpass, args.refresh)
        features, broken = to_features(data, meta.get("relation"), buildings)
        meta["box"] = list(map_box(meta["lat"], meta["lon"], meta["radius"]))

    # A saved map remembers its look. Anything typed in the command wins.
    if args.theme is None:
        args.theme = meta["theme"] if meta.get("theme") in list(THEMES) else "veld"
    if args.size is None:
        args.size = meta["size"] if meta.get("size") in list(SIZES) else "post"
    meta.update(theme=args.theme, size=args.size)
    try:
        svg, notes = render(features, meta, args.theme, args.size)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        if not args.input:
            raise
        raise MapError("%s is damaged or was made by something else." % args.input)
    out = Path(args.out) if args.out else Path(slug(meta["title"]) + (
        "-story" if args.size == "story" else "") + ".svg")
    if out.suffix.lower() != ".svg":
        out = out.with_name(out.name + ".svg")
    if not out.parent.is_dir():
        raise MapError("The folder %s does not exist." % out.parent)
    write_whole(out, svg)
    print("Poster: %s (%.1f MB)" % (out, out.stat().st_size / 1e6))
    if broken is not None:  # new data, so keep a copy
        saved = out.with_suffix(".geojson")
        write_whole(saved, to_geojson(features, meta))
        print("Data:   %s (%.1f MB)" % (saved, saved.stat().st_size / 1e6))
    if broken:
        notes.append("%d broken shapes in the data were left out." % broken)
    if not args.input and not meta.get("relation"):
        notes.append("No place boundary was found, so none is drawn.")
    for note in notes:
        print("Note: " + note)
    print("Credit to keep with the map: © OpenStreetMap contributors, openstreetmap.org/copyright")
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        return run()
    except MapError as err:
        say("Sorry: %s" % err)
        return 1
    except KeyboardInterrupt:
        say("Stopped.")
        return 130


if __name__ == "__main__":
    sys.exit(main())

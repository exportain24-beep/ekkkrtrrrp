"""Builds assets/map/*.json.gz for eilblick/maps.py (run once by hand; the videos only need the result).

  npm pack @cublya/world-atlas@3.0.0     (Natural Earth 5.1.2, public domain; UN view: Crimea belongs to Ukraine)
  npm pack i18n-iso-countries@7.14.0     (German country names, MIT)
  pip download geonamescache==3.0.2      (GeoNames places, CC BY 4.0 -> credit "GeoNames" stands on the map)
  python3 tools/build_map_data.py <world-atlas dir> <i18n dir> <geonamescache/data dir>
Kosovo is drawn as a country of its own (recognised by Germany), taken from the "independent" file.
"""
import gzip
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

atlas, iso, geo = (Path(a) for a in sys.argv[1:4])
OUT = Path(__file__).resolve().parent.parent / "assets" / "map"
OUT.mkdir(parents=True, exist_ok=True)
Q = 100                                                       # 0.01 degree, about 1 km
FULL = {"UA", "RU", "BY", "PL", "IL", "PS", "LB", "SY", "IR", "TR", "FR", "IT", "ES", "GB", "NL", "BE", "DK", "CZ", "HU", "RO", "RS", "GR"}

NEWS = {"RU": "Russland", "US": "USA", "GB": "Großbritannien", "CZ": "Tschechien", "KP": "Nordkorea", "KR": "Südkorea", "IR": "Iran", "SY": "Syrien", "MD": "Moldau", "TW": "Taiwan",
        "PS": "Palästinensische Gebiete", "CD": "DR Kongo", "CG": "Kongo", "LA": "Laos", "TZ": "Tansania", "VE": "Venezuela", "BO": "Bolivien", "MK": "Nordmazedonien", "BN": "Brunei",
        "VA": "Vatikan", "AE": "Emirate", "BY": "Belarus", "NL": "Niederlande", "FM": "Mikronesien", "CI": "Elfenbeinküste"}      # as they are called in the news


def rings(topo, geom):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]

    def arc(i):
        if i not in cache:
            a = np.cumsum(np.array(topo["arcs"][i]), axis=0) * [sx, sy] + [tx, ty]
            s = cv2.approxPolyDP(a.astype(np.float32).reshape(-1, 1, 2), 0.008, False).reshape(-1, 2)   # per arc: neighbours keep one border
            cache[i] = np.round(s * Q).astype(int).tolist()
        return cache[i]
    out = []
    polys = [geom["arcs"]] if geom["type"] == "Polygon" else geom["arcs"]
    for poly in polys:
        for ring in poly:
            pts = []
            for i in ring:
                a = arc(i) if i >= 0 else arc(~i)[::-1]
                pts += a[1:] if pts else a
            if len(pts) >= 4:
                flat = [pts[0][0], pts[0][1]]
                for p, q in zip(pts, pts[1:]):
                    if p != q:
                        flat += [q[0] - p[0], q[1] - p[1]]
                if len(flat) >= 8:
                    out.append(flat)
    return out


cache = {}
de = json.loads((iso / "langs/de.json").read_text())["countries"]
topo = json.loads((atlas / "countries-10m.json").read_text())
world = []
for g in topo["objects"]["countries"]["geometries"]:
    if not g.get("arcs"):
        continue
    p = g["properties"]
    cc = {"France": "FR", "Norway": "NO", "Taiwan": "TW"}.get(p["name"], p.get("isoA2") or "")     # Natural Earth has no ISO code for these three
    name = NEWS.get(cc) or de.get(cc) or p["name"]
    world.append({"cc": cc if re.fullmatch("[A-Z]{2}", cc) else "", "name": name[0] if isinstance(name, list) else name, "rings": rings(topo, g)})
cache = {}
topo = json.loads((atlas / "countries-independent-10m.json").read_text())
for g in topo["objects"]["countries"]["geometries"]:
    if g["properties"]["name"] == "Kosovo":
        world.append({"cc": "XK", "name": "Kosovo", "rings": rings(topo, g)})


def dump(name, obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
    with open(OUT / name, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0, compresslevel=9) as z:
        z.write(raw)
    print(name, len(raw), (OUT / name).stat().st_size)


dump("world.json.gz", world)
places = {}
small = json.loads((geo / "cities1000.json").read_text())
for c in small.values():
    cc, pop = c["countrycode"], c["population"]
    home = cc in ("DE", "AT", "CH", "LI", "LU", "GL")
    if not home and pop < 15000:
        continue
    names = {c["name"]}
    if pop >= 100000 or cc in FULL or (home and pop >= 15000):
        names |= {n for n in c["alternatenames"] if re.fullmatch(r"[A-Za-zÄÖÜäöüßéèáàâêîôûçñóíúčšžćłńśźżőűřěýůď .'\-]{%d,28}" % (3 if pop > 1000000 else 4), n)}
    places[str(c["geonameid"])] = [round(c["latitude"], 3), round(c["longitude"], 3), cc, pop, sorted(names)]
dump("places.json.gz", list(places.values()))

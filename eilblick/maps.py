"""Map shot of the FOKUS video: a beat that is about a place shows where it is, instead of one more portrait.

Optional field of a beat in plan.json (without it nothing changes):
  "map": {"places": [{"name": "Havanna", "country": "CU", "on": "Havanna"}]}
  "map": {"places": [{"name": "Ramstein", "country": "DE", "lat": 49.45, "lon": 7.6}, {"country": "RU", "on": "Russland"}]}
1-3 places. `name` in German; coordinates come from the place list (assets/map), so none are needed for towns; a small place or a region
needs lat/lon (checked against the country). Only `country` = the whole country is shown. The first country is red.
Borders: Natural Earth in the UN view (Crimea = Ukraine) plus Kosovo; places: GeoNames.
"""
from __future__ import annotations

import gzip
import json
import math
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from .config import ROOT

try:
    import cv2
except ImportError:                                           # then the photo stays
    cv2 = None

DATA = ROOT / "assets" / "map"
W, H = 1080, 1920
CX, CY = 540, 600                                             # the place stands here: under the logo bar, above the lower third
KM = 6371.0
CREDIT = "Karte: Natural Earth, GeoNames"
SHOW = 3.0                                                    # at least this long before the photos come back
# orientation: well-known cities under their German names
KNOWN = """Berlin DE|Hamburg DE|München DE|Köln DE|Frankfurt am Main DE|Stuttgart DE|Leipzig DE|Dresden DE|Hannover DE|Nürnberg DE|Bremen DE|Wien AT|Salzburg AT|Graz AT|
Innsbruck AT|Zürich CH|Bern CH|Genf CH|Paris FR|Lyon FR|Marseille FR|Straßburg FR|Bordeaux FR|Brüssel BE|Amsterdam NL|Luxemburg LU|London GB|Manchester GB|Edinburgh GB|
Dublin IE|Madrid ES|Barcelona ES|Sevilla ES|Valencia ES|Lissabon PT|Rom IT|Mailand IT|Neapel IT|Palermo IT|Venedig IT|Athen GR|Thessaloniki GR|Kopenhagen DK|Oslo NO|Bergen NO|
Stockholm SE|Göteborg SE|Helsinki FI|Tallinn EE|Riga LV|Vilnius LT|Warschau PL|Krakau PL|Danzig PL|Posen PL|Prag CZ|Brünn CZ|Bratislava SK|Budapest HU|Ljubljana SI|Zagreb HR|
Sarajevo BA|Belgrad RS|Skopje MK|Tirana AL|Sofia BG|Bukarest RO|Chișinău MD|Kiew UA|Charkiw UA|Odessa UA|Lwiw UA|Dnipro UA|Donezk UA|Saporischschja UA|Minsk BY|Moskau RU|
Sankt Petersburg RU|Kaliningrad RU|Rostow am Don RU|Wolgograd RU|Kasan RU|Jekaterinburg RU|Nowosibirsk RU|Istanbul TR|Ankara TR|Izmir TR|Tiflis GE|Jerewan AM|Baku AZ|Damaskus SY|
Beirut LB|Jerusalem IL|Tel Aviv IL|Amman JO|Bagdad IQ|Teheran IR|Isfahan IR|Riad SA|Dubai AE|Doha QA|Sanaa YE|Kabul AF|Islamabad PK|Karatschi PK|Neu-Delhi IN|Mumbai IN|
Dhaka BD|Peking CN|Shanghai CN|Hongkong HK|Taipeh TW|Tokio JP|Osaka JP|Seoul KR|Pjöngjang KP|Hanoi VN|Bangkok TH|Manila PH|Jakarta ID|Singapur SG|Sydney AU|Canberra AU|
Kairo EG|Tripolis LY|Tunis TN|Algier DZ|Casablanca MA|Rabat MA|Khartum SD|Addis Abeba ET|Nairobi KE|Mogadischu SO|Lagos NG|Abuja NG|Dakar SN|Bamako ML|Kinshasa CD|Kapstadt ZA|
Johannesburg ZA|Washington US|New York US|Chicago US|Los Angeles US|San Francisco US|Houston US|Miami US|Atlanta US|Denver US|Seattle US|Toronto CA|Ottawa CA|Montreal CA|Vancouver CA|
Mexiko-Stadt MX|Havanna CU|Kingston JM|Panama-Stadt PA|Caracas VE|Bogotá CO|Quito EC|Lima PE|La Paz BO|Santiago CL|Buenos Aires AR|Montevideo UY|Brasília BR|São Paulo BR|Rio de Janeiro BR|
Nuuk GL|Reykjavík IS"""
ALIAS = {"chișinău": "chisinau", "rostow am don": "rostov-na-donu", "washington": "washington d.c.", "new york": "new york city", "neu-delhi": "new delhi", "mexiko-stadt": "mexico city", "panama-stadt": "panamá",
         "sankt petersburg": "saint petersburg", "frankfurt": "frankfurt am main", "pjöngjang": "pyongyang", "peking": "beijing", "hongkong": "hong kong", "saporischschja": "zaporizhzhya"}


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s).strip().lower())


@lru_cache(1)
def world() -> list[dict]:
    out = json.loads(gzip.decompress((DATA / "world.json.gz").read_bytes()))
    for c in out:
        c["ll"] = [np.cumsum(np.array(r, dtype=np.int64).reshape(-1, 2), axis=0) / 100.0 for r in c["rings"]]
    return out


@lru_cache(1)
def _places() -> dict:
    idx: dict = {}
    for lat, lon, cc, pop, names in json.loads(gzip.decompress((DATA / "places.json.gz").read_bytes())):
        for n in names:
            idx.setdefault(_norm(n), []).append((pop, lat, lon, cc))
    return idx


def find(name: str, cc: str = ""):
    """(lat, lon, country) of the largest town of that name, or None."""
    for key in (_norm(name), ALIAS.get(_norm(name), "")):
        hit = [p for p in _places().get(key, []) if not cc or p[3] == cc]
        if hit:
            p = max(hit)
            return p[1], p[2], p[3]
    return None


def country(cc: str):
    return next((c for c in world() if c["cc"] == cc), None)


def _inside(c: dict, lat: float, lon: float, slack: float = 0.35) -> bool:
    """In the country, or at most about 30 km off its coast or border."""
    odd = False
    for r in c["ll"]:
        x, y = r[:, 0], r[:, 1]
        if lon < x.min() - slack or lon > x.max() + slack or lat < y.min() - slack or lat > y.max() + slack:
            continue
        x2, y2 = np.roll(x, 1), np.roll(y, 1)
        m = (y > lat) != (y2 > lat)
        odd ^= bool(np.count_nonzero(m & (lon < (x2 - x) * (lat - y) / np.where(m, y2 - y, 1) + x)) % 2)
        if np.hypot((x - lon) * math.cos(math.radians(lat)), y - lat).min() < slack:
            return True
    return odd


def errors(m, voice: str = "") -> list[str]:
    """What is wrong with a map field (used by validate-plan); an empty list = fine."""
    pl = m.get("places") if isinstance(m, dict) else None
    if not isinstance(pl, list) or not 1 <= len(pl) <= 3 or not all(isinstance(p, dict) for p in pl):
        return ['map: {"places": [{"name": "Havanna", "country": "CU", "on": "Havanna"}]} with 1–3 places']
    out, spoken = [], {_word(w) for w in voice.split()}
    for p in pl:
        cc, name = p.get("country", ""), p.get("name", "")
        tag = f"map „{name or cc}“"
        c = country(cc) if isinstance(cc, str) and re.fullmatch("[A-Z]{2}", cc) else None
        if c is None:
            out.append(f"{tag}: country = ISO code with two capitals (DE, UA, US …)")
            continue
        if not isinstance(name, str) or len(name) > 24:
            out.append(f"{tag}: name max 24 chars")
            continue
        if p.get("on") and voice and _word(p["on"]) not in spoken:
            out.append(f"{tag}: the word „{p['on']}“ is not spoken in this beat")
        la, lo = p.get("lat"), p.get("lon")
        if la is None and lo is None:
            if name and find(name, cc) is None and _norm(name) != _norm(c["name"]):
                out.append(f"{tag}: not in the place list of {c['name']} – give lat and lon")
        elif not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (la, lo)):
            out.append(f"{tag}: lat and lon must be numbers")
        elif not _inside(c, la, lo):
            out.append(f"{tag}: {la}, {lo} is not in {c['name']}")
    return out


def _word(w) -> str:
    return re.sub(r"[^\wäöüß]", "", str(w).lower())


def _soft(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


class Map:
    """Flight from the wide view down to the place. The countries are drawn per frame while the camera flies; afterwards one
    large picture is moved gently, so the shot never freezes and costs almost nothing."""
    FLY = 1.9

    def __init__(self, spec: dict, start: float, words: list, font):
        if cv2 is None:
            raise RuntimeError("opencv missing")
        self.font, self.t0 = font, start
        self.spots, last = [], start
        for i, p in enumerate(spec["places"]):
            c = country(p["country"])
            name = p.get("name") or c["name"]
            pos = (p["lat"], p["lon"]) if p.get("lat") is not None else find(name, p["country"]) if _norm(name) != _norm(c["name"]) else None
            on = _word(p.get("on") or name.split()[0])
            hit = next((a for w, a, _ in words if _word(w) == on and a >= start), None)
            at = max(start + 0.45, hit - 0.08) if hit is not None else (start + 0.6 if i == 0 else last + 0.7)
            last = max(at, last)
            self.spots.append({"cc": c["cc"], "land": c, "name": name, "pos": pos and pos[:2], "at": at})
        for s in sorted(self.spots, key=lambda q: _area(max(q["land"]["ll"], key=_area))):
            if s["pos"] is None:                              # a whole country: its label stands in the middle of its largest part,
                r = max(s["land"]["ll"], key=_area)           # next to another place on the side that faces it (Russia next to Ukraine)
                near = next((q["pos"] for q in self.spots if q is not s and q["pos"]), None)
                s["pos"], s["whole"] = _middle(r, near), True
        la = [s["pos"][0] for s in self.spots]
        lo = [s["pos"][1] for s in self.spots]
        if max(lo) - min(lo) > 180:
            lo = [v + 360 if v < 0 else v for v in lo]
        self.lat0, self.lon0 = (max(la) + min(la)) / 2, (max(lo) + min(lo)) / 2
        self._project()
        self.near = self._span()
        self.wide = min(9000.0, max(self.near * 3.2, 3000.0))
        self.aim = self._aim()
        self.still = None
        self.notes = self._notes()

    # ---- geometry: equal-area projection round the middle, in km
    def xy(self, lat, lon):
        la, lo = np.radians(lat), np.radians(np.asarray(lon) - self.lon0)
        a = math.radians(self.lat0)
        c = 1 + math.sin(a) * np.sin(la) + math.cos(a) * np.cos(la) * np.cos(lo)
        k = KM * np.sqrt(2 / np.maximum(c, 0.02))
        return k * np.cos(la) * np.sin(lo), -k * (math.cos(a) * np.sin(la) - math.sin(a) * np.cos(la) * np.cos(lo))

    def _project(self):
        self.shapes = []
        mine = {s["cc"] for s in self.spots}
        for c in world():
            rs = []
            for r in c["ll"]:
                x, y = self.xy(r[:, 1], r[:, 0])
                if np.hypot(x, y).min() < 7000 and np.hypot(x, y).max() < 11500:
                    rs.append(np.stack([x, y], 1))
            if rs:
                self.shapes.append((c, rs, c["cc"] in mine and c["cc"] != ""))
        for s in self.spots:
            s["xy"] = np.array([float(v) for v in self.xy(*s["pos"])])

    def _span(self) -> float:
        """Width of the final view in km: the country can be recognised, the place is not lost in it."""
        p = np.array([s["xy"] for s in self.spots])
        spread = max(np.ptp(p[:, 0]) * 1.75, np.ptp(p[:, 1]) * 2.1) if len(p) > 1 else 0
        first = self.spots[0]
        part = min((r for c, rs, m in self.shapes if m and c is first["land"] for r in rs if len(r) > 3),
                   key=lambda r: np.hypot(*(r - first["xy"]).T).min() - 0.05 * math.sqrt(abs(_area(r))), default=None)
        size = 0 if part is None else max(np.ptp(part[:, 0]) * 1.2, np.ptp(part[:, 1]) * 1.25)
        return float(max(spread, min(max(size, 620.0), 6000.0 if first.get("whole") else 2300.0)))

    def _aim(self):
        """The camera looks a little from the place towards the middle of its country, so the country is not cut off."""
        q = self.spots[0]
        if len(self.spots) > 1 or q.get("whole"):
            return np.zeros(2)
        r = max((r for c, rs, m in self.shapes if m for r in rs), key=_area)
        far = (r.min(0) + r.max(0)) / 2 - q["xy"]
        lim = self.near * np.array([0.2, 0.17])
        return np.clip(far * 0.6, -lim, lim)

    # ---- drawing
    def _land(self, w: int, h: int, scale: float, cx: float, cy: float, off=(0.0, 0.0)) -> np.ndarray:
        """Countries as an RGB picture; scale px per km, the middle of the projection stands at cx, cy."""
        fx = 4                                                # sub-pixel precision: borders glide, they do not hop
        def px(r):
            p = r * scale + [cx + off[0], cy + off[1]]
            return np.round(np.clip(p, -9000, 9000) * (1 << fx)).astype(np.int32)
        seen = []
        for c, rs, mine in self.shapes:
            q = [px(r) for r in rs]
            q = [p for p in q if p[:, 0].max() > 0 and p[:, 1].max() > 0 and p[:, 0].min() < (w << fx) and p[:, 1].min() < (h << fx)]
            if q:
                seen.append((q, mine, c["cc"]))
        mask = np.zeros((h, w), np.uint8)
        for q, _, _ in seen:
            for p in q:                                       # one by one: neighbours must not cancel each other out
                cv2.fillPoly(mask, [p], 255, cv2.LINE_AA, fx)
        yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        sea = np.array([15, 35, 60], np.float32) * (1 - yy) + np.array([8, 19, 36], np.float32) * yy
        sm = cv2.resize(mask, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
        glow = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 5), (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32)[..., None] / 255
        m = mask.astype(np.float32)[..., None] / 255
        land = np.array([60, 75, 97], np.float32) + 26 * (1 - glow)       # brighter towards the coast, like light on a relief
        img = (sea + np.array([20, 48, 74], np.float32) * glow) * (1 - m) + land * m
        img = np.clip(img, 0, 255).astype(np.uint8)
        for q, _, _ in seen:
            cv2.polylines(img, q, True, (126, 143, 168), 2, cv2.LINE_AA, fx)
        hot = [(q, cc) for q, mine, cc in seen if mine]
        if hot:
            top = np.zeros((h, w), np.uint8)
            for q, _ in hot:
                for p in q:
                    cv2.fillPoly(top, [p], 255, cv2.LINE_AA, fx)
            s2 = cv2.resize(top, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
            sh = cv2.resize(cv2.GaussianBlur(s2, (0, 0), 2.4), (w, h), interpolation=cv2.INTER_LINEAR)
            sh = cv2.warpAffine(sh, np.float32([[1, 0, 9], [0, 1, 15]]), (w, h)).astype(np.float32)[..., None] / 255
            img = img.astype(np.float32) * (1 - 0.55 * sh)
            for q, cc in hot[::-1]:
                one = np.zeros((h, w), np.uint8)
                for p in q:
                    cv2.fillPoly(one, [p], 255, cv2.LINE_AA, fx)
                a = one.astype(np.float32)[..., None] / 255
                first = cc == self.spots[0]["cc"]
                col = np.array([196, 34, 42] if first else [122, 134, 156], np.float32)
                inner = cv2.resize(cv2.GaussianBlur(cv2.resize(one, (w // 8, h // 8), interpolation=cv2.INTER_AREA), (0, 0), 3), (w, h)).astype(np.float32)[..., None] / 255
                img = img * (1 - a) + (col * (0.72 + 0.12 * yy) + 34 * (1 - inner)) * a
            img = np.clip(img, 0, 255).astype(np.uint8)
            for q, _ in hot:
                cv2.polylines(img, q, True, (255, 236, 236), 3, cv2.LINE_AA, fx)
        return img

    def _view(self, t: float):
        """scale and the place of the middle on screen at time t."""
        k = _soft((t - self.t0 + 0.25) / self.FLY)            # already under way at the cut
        width = math.exp(math.log(self.wide) * (1 - k) + math.log(self.near) * k)
        drift = 1 + 0.012 * max(0.0, t - self.t0 - self.FLY + 0.25)
        s = W / width * drift
        return s, CX - self.aim[0] * s, CY - self.aim[1] * s + 60 * (1 - k)

    def picture(self, t: float) -> Image.Image:
        s, cx, cy = self._view(t)
        flown = t - self.t0 + 0.25 >= self.FLY
        if not flown:
            q = 0.6 if 0.12 < (t - self.t0 + 0.25) / self.FLY < 0.72 else 1.0      # fast part of the flight: nobody sees the difference
            img = self._land(int(W * q), int(H * q), s * q, cx * q, cy * q)
            if q < 1:
                img = cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)
        else:
            over = 1.1                                        # one picture drawn a little larger, from now on only moved
            s1 = W / self.near * over
            x1, y1 = CX * over - self.aim[0] * s1, CY * over - self.aim[1] * s1
            if self.still is None:
                self.still = self._land(int(W * over) + 8, int(H * over) + 8, s1, x1, y1)
            z = s / s1
            img = cv2.warpAffine(self.still, np.float32([[z, 0, cx - z * x1], [0, z, cy - z * y1]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return Image.fromarray(img)

    # ---- names
    def _notes(self):
        """Neighbouring countries and well-known cities for orientation: only where nothing overlaps, chosen for the final view."""
        s = W / self.near
        put = lambda p: (CX + (p[0] - self.aim[0]) * s, CY + (p[1] - self.aim[1]) * s)
        busy = [(40, 90, 1040, 190)]
        for q in self.spots:
            x, y = put(q["xy"])
            q["side"] = self._side(q, x, y, busy)
        out = []
        names = [_norm(q["name"]) for q in self.spots]
        free = lambda b: b[0] > 34 and b[2] < W - 34 and b[1] > 200 and b[3] < 900 and all(b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3] for o in busy)
        f = self.font("bold", 30)
        cities = []
        for row in KNOWN.replace("\n", "").split("|"):
            n, cc = row.rsplit(" ", 1)
            hit = find(n, cc)
            if hit and _norm(n) not in names:
                p = np.array([float(v) for v in self.xy(hit[0], hit[1])])
                x, y = put(p)
                if 40 < x < W - 40 and 210 < y < 890:
                    cities.append((cc != self.spots[0]["cc"], math.hypot(x - CX, y - CY), n, p, x, y))
        n_city = 0
        for _, dist, n, p, x, y in sorted(cities, key=lambda c: (c[0], c[1])):
            w = f.getlength(n)
            for b, dx, an in (((x - 12, y - 24, x + w + 28, y + 22), 18, "lm"), ((x - w - 28, y - 24, x + 12, y + 22), -18, "rm")):
                if dist > 130 and n_city < 5 and free(b):
                    busy.append((b[0] - 26, b[1] - 34, b[2] + 26, b[3] + 34))
                    out.append(("city", n, p, dx, an, f))
                    n_city += 1
                    break
        for c, rs, mine in self.shapes:
            if not c["cc"] or (mine and any(q["cc"] == c["cc"] and q.get("whole") for q in self.spots)):
                continue
            r = max(rs, key=lambda q: abs(_area(q)))
            box = np.array([put(p) for p in r])
            box[:, 0] = box[:, 0].clip(40, W - 40)
            box[:, 1] = box[:, 1].clip(210, 890)
            if np.ptp(box[:, 0]) < 60 or np.ptp(box[:, 1]) < 50:
                continue
            name = c["name"].upper()
            size = 40 if mine else 30
            fc = self.font("xbold", size)
            w = fc.getlength(name) + 3 * len(name)
            grid = [(x, y) for x in np.linspace(box[:, 0].min(), box[:, 0].max(), 9)[1:-1] for y in np.linspace(box[:, 1].min(), box[:, 1].max(), 9)[1:-1]]
            shape = box.astype(np.float32).reshape(-1, 1, 2)
            best = [(cv2.pointPolygonTest(shape, (float(x), float(y)), True), x, y) for x, y in grid]
            for depth, x, y in sorted(best, reverse=True)[:12]:
                b = (x - w / 2, y - size * 0.7, x + w / 2, y + size * 0.7)
                if depth > size * 0.6 and all(cv2.pointPolygonTest(shape, (float(q), float(y)), False) > 0 for q in (b[0] + 0.04 * w, b[2] - 0.04 * w)) and free(b):
                    busy.append(b)
                    out.append(("land" if not mine else "own", name, np.array([(x - CX) / s, (y - CY) / s]) + self.aim, 0, "mm", fc))
                    break
        return out

    def _side(self, q, x, y, busy):
        """Name plate right or left, above or below the point: inside the picture and off the other plates."""
        img = q["img"] = self._plate(q)
        w, h = img.size
        opts = [(x - w / 2, y + 30), (x - w / 2, y - h - 30), (x - w / 2, y + h + 50), (x - w / 2, y - 2 * h - 50)] if q.get("whole") else [(x + 44, y - h / 2), (x - 44 - w, y - h / 2), (x - w / 2, y - h - 46), (x - w / 2, y + 46)]
        if q.get("whole"):                                    # a large country carries its name inside, a small one below or above
            r = max((r for c, rs, _ in self.shapes if c is q["land"] for r in rs), key=_area)
            shape = ((r - self.aim) * W / self.near + [CX, CY]).astype(np.float32).reshape(-1, 1, 2)
            if all(cv2.pointPolygonTest(shape, (float(x + a * w / 2), float(y + b * h / 2)), False) > 0 for a in (-1, 1) for b in (-1, 1)):
                opts.insert(0, (x - w / 2, y - h / 2))
        for bx, by in opts + [(min(max(x - w / 2, 40), W - 40 - w), y + 46)]:
            b = (bx, by, bx + w, by + h)
            if bx >= 36 and b[2] <= W - 36 and all(b[2] < o[0] or bx > o[2] or b[3] < o[1] or by > o[3] for o in busy):
                break
        busy.append((min(b[0], x - 40), min(b[1], y - 40), max(b[2], x + 40), max(b[3], y + 40)))
        return bx - x, by - y

    def _plate(self, q) -> Image.Image:
        size = 60
        while size > 34 and self.font("black", size).getlength(q["name"]) > 520:
            size -= 2
        f, f2 = self.font("black", size), self.font("bold", 32)
        sub = "" if q.get("whole") else q["land"]["name"]
        w = int(max(f.getlength(q["name"]), f2.getlength(sub) if sub else 0)) + 56
        h = int(size * 1.36) + (42 if sub else 8)
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=10, fill=(255, 255, 255, 250))
        d.rectangle([0, 10, 9, h - 11], fill=(222, 24, 30, 255))
        d.text((30, 8 + size * 0.6), q["name"], font=f, fill=(16, 18, 25, 255), anchor="lm")
        if sub:
            d.text((30, h - 27), sub, font=f2, fill=(96, 102, 116, 255), anchor="lm")
        return img

    def names(self, fr: Image.Image, t: float):
        """Everything that must stay sharp and upright, on top of the finished map."""
        s, cx, cy = self._view(t)
        a = _soft((t - self.t0 - self.FLY * 0.55) / 0.5)
        if a > 0:
            lay = Image.new("RGBA", (W, 1040), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            for kind, n, p, dx, an, f in self.notes:
                x, y = cx + p[0] * s, cy + p[1] * s
                if kind == "city":
                    d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(232, 236, 244, int(235 * a)))
                    d.text((x + dx, y), n, font=f, fill=(232, 236, 244, int(235 * a)), anchor=an, stroke_width=3, stroke_fill=(14, 20, 32, int(200 * a)))
                else:
                    w = f.getlength(n) + 3 * len(n)
                    q = x - w / 2
                    for ch in n:                              # spaced capitals, as on every printed map
                        d.text((q, y), ch, font=f, fill=(255, 226, 226, int(215 * a)) if kind == "own" else (176, 188, 208, int(190 * a)), anchor="lm")
                        q += f.getlength(ch) + 3
            fr.alpha_composite(lay, (0, 0))
        for q in self.spots:
            e = t - q["at"]
            if e < 0:
                continue
            x, y = cx + q["xy"][0] * s, cy + q["xy"][1] * s
            pop = 1 - (1 - min(1.0, e / 0.35)) ** 4
            if not q.get("whole"):
                big = Image.new("RGBA", (360, 360), (0, 0, 0, 0))
                d = ImageDraw.Draw(big)
                for j in range(2):                            # calm rings that run out from the point
                    k = (e * 0.62 + j * 0.5) % 1
                    r = 26 + 140 * k
                    d.ellipse([180 - r, 180 - r, 180 + r, 180 + r], outline=(255, 255, 255, int(210 * (1 - k) * pop)), width=7)
                r = 40 * pop
                d.ellipse([180 - r, 180 - r, 180 + r, 180 + r], fill=(255, 255, 255, 255))
                r *= 0.64
                d.ellipse([180 - r, 180 - r, 180 + r, 180 + r], fill=(222, 24, 30, 255))
                fr.alpha_composite(big.resize((180, 180), Image.LANCZOS), (int(round(x)) - 90, int(round(y)) - 90))
            img = q["img"]
            ox, oy = q["side"]
            if pop < 1:
                img = img.copy()
                img.putalpha(img.getchannel("A").point(lambda v: int(v * pop)))
            px, py = int(round(x + ox)), int(round(y + oy + (1 - pop) * 24))
            fr.alpha_composite(img, (max(0, min(W - img.width, px)), max(0, py)))


def _area(r) -> float:
    x, y = r[:, 0], r[:, 1]
    return abs(float(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))) / 2


def _middle(r, near=None):
    """Label point (lat, lon) of an outline: the point farthest from its border, at most about 2200 km from `near` where possible."""
    k = max(0.2, math.cos(math.radians(float(r[:, 1].mean()))))
    s = (r * [k, 1]).astype(np.float32).reshape(-1, 1, 2)
    grid = [(float(a), float(b)) for a in np.linspace(s[..., 0].min(), s[..., 0].max(), 40) for b in np.linspace(s[..., 1].min(), s[..., 1].max(), 26)]
    if near:
        close = [g for g in grid if math.hypot(g[0] - near[1] * k, g[1] - near[0]) < 20 and cv2.pointPolygonTest(s, g, False) > 0]
        grid = close or grid
    x, y = max(grid, key=lambda g: min(cv2.pointPolygonTest(s, g, True), 4.0 if near else 1e9) - (0.05 * math.hypot(g[0] - near[1] * k, g[1] - near[0]) if near else 0))
    return y, x / k

"""Data shot of the FOKUS video: a beat that is about a number shows the number in proportion instead of one more portrait.

Optional field of a beat in plan.json (without it nothing changes):
  "chart": {"type": "bar",   "unit": "Mrd. €", "rows": [["Ukraine", 6.2, "sechs"], ["Israel", 1.0]]}
  "chart": {"type": "share", "value": 84, "text": "für Saičić", "rest": "alle anderen"}
  "chart": {"type": "seats", "total": 350, "majority": 176, "rows": [["PP + Vox", 186]]}
The first row is the one the sentence is about (red), the others are grey. A third entry in a row is the spoken word it appears on.
Bars always start at zero. Values come from the plan, nothing is calculated or rounded here.
"""
from __future__ import annotations

import math
import re

from PIL import Image, ImageDraw, ImageFilter

TYPES = ("bar", "share", "seats")
X0, Y0, WIDTH = 60, 226, 960
RED, GREY, INK = (226, 32, 38, 255), (150, 156, 170, 255), (255, 255, 255, 255)
DIM = (196, 200, 210, 255)
PANEL = (16, 18, 25)


def number(v: float) -> str:
    """6.2 -> 6,2 and 12000 -> 12.000 (German)."""
    s = f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) and v != int(v) else f"{int(v):,}"
    return s.replace(",", "#").replace(".", ",").replace("#", ".")


def errors(c, voice: str = "") -> list[str]:
    """What is wrong with a chart field (used by validate-plan); an empty list = fine."""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
    if not isinstance(c, dict) or c.get("type") not in TYPES:
        return [f"chart.type must be one of {', '.join(TYPES)}"]
    if c["type"] == "share":
        return [] if num(c.get("value")) and c["value"] <= 100 else ["chart share: value 0–100 needed"]
    rows = c.get("rows")
    lo, hi = (2, 4) if c["type"] == "bar" else (1, 4)
    if not isinstance(rows, list) or not lo <= len(rows) <= hi:
        return [f"chart {c['type']}: {lo}–{hi} rows needed"]
    out = []
    for r in rows:
        if not isinstance(r, (list, tuple)) or len(r) not in (2, 3) or not isinstance(r[0], str) or not num(r[1]):
            return ['chart rows: ["Name", number] or ["Name", number, "spoken word"]']
        if not r[0].strip() or len(r[0]) > 24:
            out.append(f"chart row „{r[0]}“: name 1–24 chars")
        if len(r) == 3 and voice and _norm(r[2]) not in {_norm(w) for w in voice.split()}:
            out.append(f"chart row „{r[0]}“: the word „{r[2]}“ is not spoken in this beat")
    if c["type"] == "bar" and max(r[1] for r in rows) <= 0:
        out.append("chart bar: one value must be above zero")
    if c["type"] == "seats":
        t, m = c.get("total"), c.get("majority")
        if not (isinstance(t, int) and 20 <= t <= 1000):
            out.append("chart seats: total 20–1000 needed")
        elif any(r[1] != int(r[1]) for r in rows) or sum(r[1] for r in rows) > t:
            out.append("chart seats: whole numbers, together not more than total")
        elif m is not None and not (isinstance(m, int) and 0 < m <= t):
            out.append("chart seats: majority must be a number up to total")
    return out


def _norm(w) -> str:
    return re.sub(r"[^\wäöüß]", "", str(w).lower())


def _out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 4                                  # fast start, long soft landing


class Chart:
    """Draws one chart onto a frame. Everything that stands still is drawn once."""

    def __init__(self, spec: dict, start: float, words: list, font, bottom: int):
        self.c, self.font, self.t0 = spec, font, start
        self.h = max(420, min(720, bottom - 26 - Y0))
        self.rows = [list(r) for r in spec.get("rows", [])]
        self.at = []
        last = start
        for i, r in enumerate(self.rows):
            hit = next((a for w, a, _ in words if len(r) > 2 and _norm(w) == _norm(r[2]) and a >= start), None)
            last = max(start + 0.2, hit - 0.1) if hit is not None else (start + 0.2 if i == 0 else last + 0.7)
            self.at.append(last)
        self.base = self._panel()
        self.done = None
        if spec["type"] == "seats":
            self.dots = self._dots()

    def _fit(self, text, kind, w, size, least=30):
        while size > least and self.font(kind, size).getlength(text) > w:
            size -= 2
        return self.font(kind, size)

    def _panel(self):
        img = Image.new("RGBA", (WIDTH, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, WIDTH - 1, self.h - 1], radius=22, fill=PANEL + (222,), outline=(70, 74, 86, 255), width=2)
        return img

    def draw(self, fr: Image.Image, t: float):
        q = t - self.t0
        a = _out(q / 0.35)
        if self.done is not None:
            fr.alpha_composite(self.done, (X0, Y0))
            return
        img = self.base.copy()
        still = getattr(self, "_" + self.c["type"])(img, t)
        if still and a >= 1:
            self.done = img
        if a < 1:
            img.putalpha(img.getchannel("A").point(lambda p: int(p * a)))
        fr.alpha_composite(img, (X0, Y0 + int(round((1 - a) * 46))))

    # ---- horizontal bars, zero-based
    def _bar(self, img, t):
        d = ImageDraw.Draw(img)
        top = max(r[1] for r in self.rows)
        n, pad = len(self.rows), 48
        slot = (self.h - 2 * 34) / n
        unit = str(self.c.get("unit", "")).strip()
        full = True
        fv0 = self.font("black", {2: 92, 3: 72, 4: 54}[n])
        for i, r in enumerate(self.rows):
            k = _out((t - self.at[i]) / 0.9)
            full = full and t - self.at[i] >= 0.9
            y = 34 + slot * i + slot * 0.08
            val = number(r[1] if k > 0.97 else (round(r[1] * k, 1) if isinstance(r[1], float) and r[1] != int(r[1]) else int(r[1] * k)))
            txt = number(r[1]) + (f" {unit}" if unit else "")
            fv = self._fit(txt, "black", 470, fv0.size)
            base = y + slot * 0.42
            fl = self._fit(r[0], "xbold", WIDTH - 2 * pad - fv.getlength(txt) - 40, 50 if n < 4 else 42)
            show = min(1.0, max(0.0, (t - self.at[i] + 0.12) / 0.2))
            if show <= 0:
                continue
            col = lambda c: tuple(int(p + (v - p) * show) for v, p in zip(c[:3], PANEL)) + (255,)
            d.text((pad, base), r[0], font=fl, fill=col(INK if i == 0 else DIM), anchor="ls")
            d.text((WIDTH - pad, base), val + (f" {unit}" if unit else ""), font=fv, fill=col(INK if i == 0 else DIM), anchor="rs")
            by, bh = base + slot * 0.12, slot * 0.27
            d.rounded_rectangle([pad, by, WIDTH - pad, by + bh], radius=8, fill=col((50, 54, 66)))
            w = (WIDTH - 2 * pad) * (r[1] / top) * k
            if w >= 3:
                c = RED if i == 0 else GREY
                d.rounded_rectangle([pad, by, pad + w, by + bh], radius=min(8, int(w / 2)), fill=c)
                d.rectangle([pad + 6, by + 3, pad + max(6, w - 6), by + 5], fill=(255, 120, 122, 255) if i == 0 else (190, 195, 206, 255))
        return full

    # ---- part of a whole
    def _share(self, img, t):
        v = float(self.c["value"])
        k = _out((t - self.t0 - 0.2) / 1.1)
        size = min(self.h - 60, 560)
        s2 = size * 2
        ring = Image.new("RGBA", (s2, s2), (0, 0, 0, 0))
        d = ImageDraw.Draw(ring)
        wd = int(s2 * 0.15)
        d.arc([4, 4, s2 - 5, s2 - 5], 0, 360, fill=(120, 126, 140, 255), width=wd)
        if v * k > 0.2:
            d.arc([4, 4, s2 - 5, s2 - 5], -90, -90 + 3.6 * v * k, fill=RED, width=wd)
        ring = ring.resize((size, size), Image.LANCZOS)
        text, rest = str(self.c.get("text", "")).strip(), str(self.c.get("rest", "")).strip()
        side = bool(text or rest)
        cx = 40 + size // 2 if side else WIDTH // 2
        cy = self.h // 2
        img.alpha_composite(ring, (cx - size // 2, cy - size // 2))
        d = ImageDraw.Draw(img)
        val = number(self.c["value"]) if k > 0.97 else number(int(v * k))
        f = self._fit(number(self.c["value"]) + " %", "black", size * 0.6, 150)
        d.text((cx, cy), val + " %", font=f, fill=INK, anchor="mm")
        if side:
            x, room = 40 + size + 44, WIDTH - size - 40 - 44 - 36
            lines = [(q, c, "xbold" if c is RED else "bold") for q, c in ((text, RED), (rest, GREY)) if q]
            y = cy - 62 * len(lines) + 62
            for q, c, kind in lines:
                words, rows, cur = q.split(), [], ""
                f = self.font(kind, 48)
                while max(f.getlength(w) for w in words) > room - 44 and f.size > 28:
                    f = self.font(kind, f.size - 2)
                for w in words:
                    if cur and f.getlength(cur + " " + w) > room - 44:
                        rows.append(cur)
                        cur = w
                    else:
                        cur = (cur + " " + w).strip()
                rows.append(cur)
                d.rounded_rectangle([x, y - 14, x + 26, y + 12], radius=6, fill=c)
                for j, ln in enumerate(rows[:3]):
                    d.text((x + 44, y + j * int(f.size * 1.14)), ln, font=f, fill=INK if c is RED else DIM, anchor="lm")
                y += max(124, int(f.size * 1.14) * len(rows[:3]) + 60)
        return k >= 1

    # ---- seats of a parliament
    def _dots(self):
        """Seats in rows of a half circle, numbered from the left like in a chamber."""
        total = self.c["total"]
        drawn = total if total <= 420 else total // 2        # very large houses: one dot = two seats
        n = max(4, min(11, round(math.sqrt(drawn / 3.4))))
        radii = [0.44 + 0.56 * i / (n - 1) for i in range(n)]
        cnt = [int(drawn * r / sum(radii)) for r in radii]
        for i in range(drawn - sum(cnt)):
            cnt[-1 - i % n] += 1
        pts = []
        for r, c in zip(radii, cnt):
            pts += [(math.pi * (1 - q / max(1, c - 1)), r) for q in range(c)]
        pts.sort(key=lambda p: (-p[0], p[1]))
        return pts, total / drawn, 0.56 / (n - 1)

    def _seats(self, img, t):
        pts, per, gap = self.dots
        d0 = ImageDraw.Draw(img)
        n = len(self.rows)
        legend = 74 * ((n + 1) // 2) if n > 1 else 88
        R = int(min((WIDTH - 110) / 2, self.h - legend - 120))
        cx, cy = WIDTH // 2, 88 + R
        big = Image.new("RGBA", (WIDTH * 2, (cy + 24) * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        rad = max(4, R * 2 * min(gap * 0.40, 0.030))
        cols = [RED, (240, 140, 60, 255), (196, 200, 210, 255), (120, 160, 210, 255)]
        edges, acc = [], 0
        for i, r in enumerate(self.rows):
            k = _out((t - self.at[i]) / 1.0)
            edges.append((acc / per, (acc + r[1] * k) / per, cols[i]))
            acc += r[1]
        for j, (a, r) in enumerate(pts):
            c = next((c for lo, hi, c in edges if lo <= j < hi), (92, 98, 112, 255))
            x, y = (cx + R * r * math.cos(a)) * 2, (cy - R * r * math.sin(a)) * 2
            d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=c)
        m = self.c.get("majority")
        if m:
            a = pts[min(len(pts) - 1, int(m / per) - 1)][0]
            p = [((cx + R * q * math.cos(a)) * 2, (cy - R * q * math.sin(a)) * 2) for q in (0.36, 1.07)]
            d.line(p, fill=(255, 255, 255, 255), width=8)
        img.alpha_composite(big.resize((WIDTH, cy + 24), Image.LANCZOS), (0, 0))
        if m:
            f = self.font("xbold", 40)
            tx = f"Mehrheit: {number(m)}"
            w = f.getlength(tx)
            x = min(max(p[1][0] / 2, w / 2 + 40), WIDTH - w / 2 - 40)
            d0.text((x, 44), tx, font=f, fill=INK, anchor="mm")
        f = self.font("black", max(60, int(R * 0.27)))
        k = _out((t - self.at[0]) / 1.0)
        d0.text((cx, cy - f.size * 0.36), number(self.rows[0][1] if k > 0.97 else int(self.rows[0][1] * k)), font=f, fill=INK, anchor="mm")
        y0 = cy + 58
        per_row = 1 if n == 1 else 2
        for i, r in enumerate(self.rows):
            if t < self.at[i] - 0.1:
                continue
            tx = f"{r[0]}  {number(r[1])}"
            room = (WIDTH - 96) / per_row - 46
            fl = self._fit(tx, "xbold", room, 46, 26)
            x = (WIDTH - fl.getlength(tx) - 40) / 2 if n == 1 else 48 + (i % 2) * (WIDTH - 96) / 2
            y = y0 + (i // 2) * 74
            d0.ellipse([x, y - 13, x + 26, y + 13], fill=cols[i])
            d0.text((x + 40, y), tx, font=fl, fill=INK if i == 0 else DIM, anchor="lm")
        return t - self.at[-1] >= 1.0


def backdrop(photo: Image.Image) -> Image.Image:
    """The photo of the moment, far out of focus: the story stays visible, the numbers are readable."""
    w, h = photo.size
    sm = photo.resize((w // 12, h // 12), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
    return Image.blend(sm.resize((w, h), Image.BICUBIC), Image.new("RGB", (w, h), (12, 14, 22)), 0.42)

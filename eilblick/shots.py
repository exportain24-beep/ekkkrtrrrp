"""Picture direction for the FOKUS video: which part of which press photo is seen when.

A story often has only one to three press photos. Like a documentary editor this module takes several different shots out of
each one (subject, whole scene, travel to the subject, detail) and cuts on the sentences of the voice, not on a fixed clock.
OpenCV finds faces, tells apart copies of one agency photo and removes night noise. It is optional: without it the shots are
framed by picture detail alone and nothing else changes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image

try:
    import cv2
except Exception as e:                                       # never lose a video because of the helper library
    cv2 = None
    print(f"  OpenCV not available, shots without face detection: {e}")


@dataclass
class Shot:
    start: float
    end: float
    photo: int           # index in the photo list
    kind: str            # main | wide | travel | close
    turn: int            # running number, changes the camera direction


def _smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


# ------------------------------------------------------------------ what is in the photo
def denoise(img: Image.Image) -> Image.Image:
    """Takes the coloured grain out of night and phone photos (the grade would make it crawl). Clean photos are not touched."""
    if cv2 is None:
        return img
    a = np.asarray(img)
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY).astype(np.float32)
    r = np.abs(g - cv2.GaussianBlur(g, (0, 0), 1.2))
    h, w = r.shape                                           # grain is everywhere, detail is not: the calmer tiles decide
    n = 12
    tiles = [float(np.median(r[i * h // n:(i + 1) * h // n, j * w // n:(j + 1) * w // n])) for i in range(n) for j in range(n)]
    grain = float(np.percentile(tiles, 30))
    if grain < 2.6:
        return img
    k = min(14.0, 2.2 * grain)
    out = cv2.fastNlMeansDenoisingColored(a, None, k, min(18.0, k * 1.3), 5, 15)
    return Image.fromarray(cv2.addWeighted(out, 0.9, a, 0.1, 0))


_CASCADES = None


def faces(img: Image.Image) -> tuple[list[tuple[float, float, float]], bool]:
    """Faces as (centre x, centre y, height), all 0..1 of the photo, the likely main person first (large and central), and whether
    that person is alone in the photo. A hit counts only when two detectors agree; heads seen from the side only count as company."""
    global _CASCADES
    if cv2 is None:
        return [], False
    try:
        if _CASCADES is None:
            _CASCADES = [cv2.CascadeClassifier(cv2.data.haarcascades + f"haarcascade_{k}.xml") for k in ("frontalface_alt2", "frontalface_default", "profileface")]
        w = 900
        h = max(1, int(img.height * w / img.width))
        g = cv2.equalizeHist(cv2.cvtColor(np.asarray(img.resize((w, h), Image.BILINEAR)), cv2.COLOR_RGB2GRAY))
        m = max(30, int(h * 0.075))
        a, b = (c.detectMultiScale(g, 1.08, n, minSize=(m, m)) for c, n in zip(_CASCADES[:2], (4, 4)))
        hits = [r for r in a if any(abs(r[0] + r[2] / 2 - q[0] - q[2] / 2) < 0.35 * r[2] and abs(r[1] + r[3] / 2 - q[1] - q[3] / 2) < 0.35 * r[3]
                                    and 0.6 < r[2] / q[2] < 1.7 for q in b)]
        found = sorted(((float(x + q / 2) / w, float(y + r / 2) / h, float(r) / h) for x, y, q, r in hits), key=lambda f: -f[2] * (1 - 0.8 * abs(f[0] - 0.5)))
        if not found:
            return [], False
        side = [(x + q / 2) / w for x, y, q, r in _CASCADES[2].detectMultiScale(g, 1.1, 3, minSize=(m, m))]
        side += [1 - (x + q / 2) / w for x, y, q, r in _CASCADES[2].detectMultiScale(g[:, ::-1].copy(), 1.1, 3, minSize=(m, m))]
        x0, _, fh = found[0]
        near = 0.8 * fh * h / w
        alone = not any(q[2] > 0.45 * fh for q in found[1:]) and not any(abs(q - x0) > near for q in side) and abs(x0 - 0.5) < 0.3
        return found, alone
    except Exception as e:
        print(f"  face search skipped: {e}")
        return [], False


def interest(img: Image.Image, share: float) -> tuple[float, float]:
    """Centre x of the window (share of the width) with the most detail, and of the most different second window."""
    n = 120
    g = np.asarray(img.convert("L").resize((n, 80), Image.BILINEAR), dtype=np.float32)
    e = np.abs(np.diff(g, axis=1))[:, :n - 1].sum(axis=0) + np.pad(np.abs(np.diff(g, axis=0)).sum(axis=0), (0, 0))[:n - 1]
    k = max(4, int(share * n))
    if k >= n - 2:
        return 0.5, 0.5
    s = np.convolve(e, np.ones(k) / k, "valid")
    c = (np.arange(len(s)) + k / 2) / n
    s = s / max(1e-6, s.max()) - 0.35 * np.abs(c - 0.5)      # a slight pull to the middle: photographers put the subject there
    first = float(c[int(np.argmax(s))])
    far = s - 2.0 * np.maximum(0, 0.6 * share - np.abs(c - first))
    return first, float(c[int(np.argmax(far))])


def same_photo(a: Image.Image, b: Image.Image) -> bool:
    """True when b is another crop or size of the agency photo a (two outlets, one picture)."""
    if cv2 is None:
        return False
    try:
        def prep(im, w):
            g = cv2.cvtColor(np.asarray(im.resize((w, max(8, int(im.height * w / im.width))), Image.BILINEAR)), cv2.COLOR_RGB2GRAY)
            return cv2.GaussianBlur(g, (0, 0), 1.0)
        for big, small in ((a, b), (b, a)):
            base = prep(big, 200)
            for q in np.linspace(0.5, 1.0, 21):
                t = prep(small, int(200 * q))
                m = 0.1                                      # the middle of the smaller one must be found in the bigger one
                y, x = int(t.shape[0] * m), int(t.shape[1] * m)
                t = t[y:t.shape[0] - y, x:t.shape[1] - x]
                if t.shape[0] >= base.shape[0] or t.shape[1] >= base.shape[1] or t.std() < 6:
                    continue
                if cv2.matchTemplate(base, t, cv2.TM_CCOEFF_NORMED).max() > 0.9:
                    return True
    except Exception as e:
        print(f"  photo comparison skipped: {e}")
    return False


# ------------------------------------------------------------------ when is it seen
def plan_shots(beats: list, total: float, n_photos: int, per: float) -> list[Shot]:
    """One new shot with every sentence, long sentences get two or three. A photo that comes back is shown in another way."""
    order = ["main", "travel", "close", "wide"]
    marks = [0.0] + [b.start for b in beats[1:]] + [total]
    out: list[Shot] = []
    seen = [0] * max(1, n_photos)
    for a, b in zip(marks, marks[1:]):
        if b - a < 0.2:
            continue
        k = max(1, int(round((b - a) / per)))
        for q in range(k):
            i = len(out)
            p = i % max(1, n_photos)
            out.append(Shot(a + (b - a) * q / k, a + (b - a) * (q + 1) / k, p, order[seen[p] % len(order)], i))
            seen[p] += 1
    return out


class Director:
    """Turns a photo and a kind of shot into the picture for the stage (w x h)."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.info = {}
        self.soft = {}

    def look(self, key, img: Image.Image) -> dict:
        if key not in self.info:
            share = min(1.0, img.height * self.w / self.h / img.width)     # width of the photo that one full-height shot shows
            f, alone = faces(img)
            first, far = interest(img, share)
            x = f[0][0] if f else first
            if f:                                            # the other person, else the side the main shot does not show
                others = [q[0] for q in f[1:] if q[2] > 0.5 * f[0][2] and abs(q[0] - x) > 0.4 * share]
                far = others[0] if others else (far if abs(far - x) > 0.4 * share else (0.0 if x > 0.5 else 1.0))
            self.info[key] = {"share": share, "face": f[0] if f else None, "alone": alone, "x": x, "far": far}
        return self.info[key]

    def window(self, img, cx, cy, size, w=None, h=None):
        """Crop of the stage's shape; size 1 = as large as the photo allows. The crop never leaves the photo."""
        w, h = w or self.w, h or self.h
        s = min(img.width / w, img.height / h) * min(1.0, size)
        cw, ch = w * s, h * s
        x = min(max(cx * img.width - cw / 2, 0), img.width - cw)
        y = min(max(cy * img.height - ch / 2, 0), img.height - ch)
        return img.resize((w, h), Image.BICUBIC, box=(x, y, x + cw, y + ch))

    def picture(self, key, img: Image.Image, shot: Shot, loc: float, k: float) -> Image.Image:
        """loc = 0..1 of the shot, k = the same eased like a camera that moves at once and then glides."""
        i = self.look(key, img)
        x, face = i["x"], i["face"]
        side = 1 if shot.turn % 2 else -1
        # eyes in the upper third; without a face the middle of the photo
        eye = lambda size: face[1] + 0.13 * size if face else 0.47
        if shot.kind == "wide" and img.width / img.height > 1.15:
            return self.wide(key, img, i, k)
        if shot.kind == "travel" and abs(i["far"] - x) > 0.18:
            reach = min(abs(i["far"] - x), 0.62 * i["share"])    # never faster than about half a frame per shot
            x0 = x + math.copysign(reach, i["far"] - x)
            # stays inside the photo from the first frame on, otherwise the move would stand still at the edge
            lo, hi = i["share"] * 0.47, 1 - i["share"] * 0.47
            x0, x1 = (min(max(q, lo), hi) if lo < hi else 0.5 for q in (x0, x))
            return self.window(img, x0 + (x1 - x0) * _smooth(0.04 + 0.96 * loc), eye(0.94), 0.94)
        if shot.kind in ("close", "travel"):
            # not closer than the photo has pixels for
            floor = max(0.62, min(0.9, 400 / max(1.0, min(img.width, img.height * self.w / self.h))))
            want = min(0.86, max(floor, face[2] * 2.9)) if face else max(floor, 0.68)
            if face and not i["alone"]:                      # never a close-up of somebody who may only stand next to the person in the news
                want = 0.88
            cx = x if face or shot.kind == "travel" else (x + i["far"]) / 2
            return self.window(img, cx, eye(want) if face else 0.5, want * (1.06 - 0.06 * k))
        z0, z1 = (0.99, 0.90) if side < 0 else (0.90, 0.99)
        z = z0 + (z1 - z0) * k
        return self.window(img, x + side * 0.012 * (k - 0.5), eye(z), z)

    def wide(self, key, img, i, k):
        """The whole scene: nearly the full width of the press photo, sharp, on its own soft enlargement."""
        w, h = self.w, self.h
        ph = int(min(800, w * img.height / img.width * 1.32))
        if key not in self.soft:
            bg = self.window(img, i["x"], 0.45, 0.9, w // 10, h // 10)
            from PIL import ImageFilter
            bg = bg.filter(ImageFilter.GaussianBlur(5)).resize((w, h), Image.BILINEAR)
            self.soft[key] = Image.blend(bg, Image.new("RGB", (w, h), (10, 11, 15)), 0.42)
        out = self.soft[key].copy()
        y = 226
        out.paste((236, 236, 240), (0, y - 5, w, y + ph + 5))
        out.paste(self.window(img, i["x"], 0.45, 1 - 0.05 * k, w, ph), (0, y))
        return out

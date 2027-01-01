"""Picture direction for the FOKUS video: which part of which press photo is seen when.

A story often has only one to three press photos. Like a documentary editor this module takes several different shots out of
each one (subject, whole scene, travel to the subject, detail) and cuts on the sentences of the voice, not on a fixed clock.
OpenCV finds faces, tells apart copies of one agency photo and removes night noise. It is optional: without it the shots are
framed by picture detail alone and nothing else changes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from PIL import Image, ImageFilter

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
    kind: str            # main | wide | travel | close | duo
    turn: int            # running number, changes the camera direction
    other: int = -1      # duo: the second photo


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


def head_hint(img: Image.Image) -> tuple[float, float, float] | None:
    """A head the strict search misses (tilted, looking down): searched again mirrored and tilted by 15 degrees, believed only when
    at least three tries of two detectors agree. Good enough to keep the head inside the frame, never for a close-up."""
    if cv2 is None:
        return None
    try:
        w = 700
        h = max(1, int(img.height * w / img.width))
        g = cv2.equalizeHist(cv2.cvtColor(np.asarray(img.resize((w, h), Image.BILINEAR)), cv2.COLOR_RGB2GRAY))
        m = max(60, int(h * 0.2))
        hits = []
        for name in ("frontalface_alt2", "frontalface_default", "frontalface_alt"):
            c = cv2.CascadeClassifier(cv2.data.haarcascades + f"haarcascade_{name}.xml")
            for flip in (False, True):
                for deg in (-15, 0, 15):
                    a = g[:, ::-1].copy() if flip else g
                    rot = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1)
                    if deg:
                        a = cv2.warpAffine(a, rot, (w, h), borderMode=cv2.BORDER_REPLICATE)
                    back = cv2.invertAffineTransform(rot)
                    for x, y, q, r in c.detectMultiScale(a, 1.06, 4, minSize=(m, m)):
                        px, py = back @ np.array([x + q / 2, y + r / 2, 1.0])
                        hits.append((w - px if flip else px, py, float(r), name))
        best = []
        for q in hits:
            same = [o for o in hits if math.hypot(o[0] - q[0], o[1] - q[1]) < 0.35 * q[2] and 0.7 < o[2] / q[2] < 1.45]
            if len(same) > len(best) and len({o[3] for o in same}) >= 2:
                best = same
        if len(best) < 3:
            return None
        x, y, r = (float(np.median([o[j] for o in best])) for j in range(3))
        return x / w, y / h, r / h
    except Exception as e:
        print(f"  head search skipped: {e}")
        return None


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


def subject(img: Image.Image) -> tuple[float, float] | None:
    """Centre (x, y) of the thing the photo is about when no head was found (a jumper under his helmet, a car, a ship): colours that are
    rare in the photo, sit together in one place and do not run out at its edge. Texture does not count: detail alone put the camera
    on the gravel beside the ski jumper (1 Jan 2027). None when nothing stands out clearly enough."""
    if cv2 is None:
        return None
    try:
        n = 200
        h = max(40, int(img.height * n / img.width))
        a = cv2.cvtColor(np.asarray(img.resize((n, h), Image.BOX)).astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
        px = cv2.GaussianBlur(a, (0, 0), 1.2).reshape(-1, 3)
        cv2.setRNGSeed(7)                                    # the same photo is always framed the same way
        c = cv2.kmeans(px, 14, None, (3, 25, 0.5), 2, cv2.KMEANS_PP_CENTERS)[2]
        w = np.exp(-((px[:, None] - c[None]) ** 2).sum(2) / 162.0)
        w /= w.sum(1, keepdims=True) + 1e-9
        yy, xx = np.mgrid[0:h, 0:n]
        x, y = (xx / n).ravel(), (yy / h).ravel()
        m = w.sum(0) + 1e-6
        mx, my = (w * x[:, None]).sum(0) / m, (w * y[:, None]).sum(0) / m
        spread = (w * ((x[:, None] - mx) ** 2 + ((y[:, None] - my) * h / n) ** 2)).sum(0) / m
        contrast = (np.sqrt(((c[:, None] - c[None]) ** 2).sum(2)) * (m / m.sum())[None]).sum(1)
        rim = np.ones((h, n), bool)
        rim[5:-5, 5:-5] = False
        edge = (w * rim.ravel()[:, None]).sum(0) / m / rim.mean()
        s = (w * (contrast * np.exp(-2.25 * spread / spread.mean() - 1.1 * edge))).sum(1).reshape(h, n).astype(np.float32)
        s = cv2.GaussianBlur(s, (0, 0), 4)
        s = np.maximum(0, s - np.percentile(s, 60))
        s *= np.exp(-((xx / n - 0.5) ** 2 / 0.353 + (yy / h - 0.5) ** 2 / 0.405))
        k = max(20, int(n * min(0.34, img.height * 0.777 / img.width)))       # at most the width of one full-height shot
        col = s.sum(0) / (s.sum() + 1e-9)
        win = np.convolve(col, np.ones(k), "valid")
        i = int(win.argmax())
        if win[i] < 0.66 or win[i] < 2.0 * k / n:            # spread over the photo: no clear subject
            return None
        q = s[:, i:i + k] ** 1.5
        return float((q.sum(0) * (np.arange(i, i + k) + 0.5)).sum() / q.sum() / n), float((q.sum(1) * (np.arange(h) + 0.5)).sum() / q.sum() / h)
    except Exception as e:
        print(f"  subject search skipped: {e}")
        return None


def overlaps(a: Image.Image, b: Image.Image) -> bool:
    """True when a and b are two crops of one photo that only share a part of it: matching points must agree on one pure shift and
    scale, and the pixels of the shared part must be equal over at least 45 % of the smaller picture."""
    def prep(im, w=640):
        return cv2.cvtColor(np.asarray(im.resize((w, max(8, int(im.height * w / im.width))), Image.BILINEAR)), cv2.COLOR_RGB2GRAY)
    ga, gb = prep(a), prep(b)
    orb = cv2.ORB_create(1500)
    (ka, da), (kb, db) = orb.detectAndCompute(ga, None), orb.detectAndCompute(gb, None)
    if da is None or db is None or len(ka) < 30 or len(kb) < 30:
        return False
    good = [m[0] for m in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(db, da, k=2) if len(m) == 2 and m[0].distance < 0.8 * m[1].distance]
    if len(good) < 20:
        return False
    mat, ok = cv2.estimateAffinePartial2D(np.float32([kb[m.queryIdx].pt for m in good]), np.float32([ka[m.trainIdx].pt for m in good]),
                                          method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if mat is None or int(ok.sum()) < 20 or abs(mat[1, 0]) > 0.03 * abs(mat[0, 0]) or not 0.3 < mat[0, 0] < 3.3:
        return False
    size = (ga.shape[1], ga.shape[0])
    seen = cv2.erode(cv2.warpAffine(np.full_like(gb, 255), mat, size), np.ones((5, 5), np.uint8)) > 250
    if seen.sum() < 0.45 * min(ga.size, gb.size * mat[0, 0] ** 2):
        return False
    p = cv2.GaussianBlur(ga, (0, 0), 2)[seen].astype(np.float32)
    q = cv2.GaussianBlur(cv2.warpAffine(gb, mat, size), (0, 0), 2)[seen].astype(np.float32)
    return float(np.corrcoef(p, q)[0, 1]) > 0.9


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
        return overlaps(a, b)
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
    # the closing question has no lower third: two pictures of the story fill the frame instead of one with a black field below it.
    # The first photo stands on top, so the loop back to frame 0 is a match.
    if n_photos > 1 and out and len(beats) > 1 and out[-1].start >= beats[-1].start - 0.01 and out[-1].end - out[-1].start >= 1.6:
        out[-1] = replace(out[-1], kind="duo", photo=0, other=next((c.photo for c in reversed(out[:-1]) if c.photo), 1))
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
            head = f[0] if f else head_hint(img)
            if head and not f:
                x = head[0]
            spot = None if head else subject(img)
            if spot:
                x = spot[0]
                far = far if abs(far - x) > 0.4 * share else (0.0 if x > 0.5 else 1.0)
            if f:                                            # the other person, else the side the main shot does not show
                others = [q[0] for q in f[1:] if q[2] > 0.5 * f[0][2] and abs(q[0] - x) > 0.4 * share]
                far = others[0] if others else (far if abs(far - x) > 0.4 * share else (0.0 if x > 0.5 else 1.0))
            self.info[key] = {"share": share, "face": f[0] if f else None, "head": head, "alone": alone, "x": x, "far": far, "spot": spot}
        return self.info[key]

    def window(self, img, cx, cy, size, w=None, h=None):
        """Crop of the stage's shape; size 1 = as large as the photo allows. The crop never leaves the photo."""
        w, h = w or self.w, h or self.h
        s = min(img.width / w, img.height / h) * min(1.0, size)
        cw, ch = w * s, h * s
        x = min(max(cx * img.width - cw / 2, 0), img.width - cw)
        y = min(max(cy * img.height - ch / 2, 0), img.height - ch)
        return img.resize((w, h), Image.BICUBIC, box=(x, y, x + cw, y + ch))

    BAR = 196            # the logo bar ends here: hair and forehead stay below it

    def framed(self, img, i, cx, cy, size):
        """window(), but the head stays whole and below the logo bar. Press photos are often cut tight above the hair: then the
        photo stands a little lower and runs on upwards as its own soft reflection."""
        head = i["head"]
        s = min(img.width / self.w, img.height / self.h) * min(1.0, size)
        if not head:
            return self.window(img, cx, cy, size)
        ch = self.h * s
        y = min(max(cy * img.height - ch / 2, 0), img.height - ch)
        hair = (head[1] - 0.82 * head[2]) * img.height
        short = self.BAR - (hair - y) / s                    # stage pixels the hair is too high
        if short <= 0 or abs(head[0] - cx) > 0.5 * i["share"] + 0.1:
            return self.window(img, cx, cy, size)
        up = min(y, short * s)
        drop = int(min(self.BAR, short - up / s))
        if drop < 6:
            return self.window(img, cx, (y - up + ch / 2) / img.height, size)
        h = self.h - drop
        s = min(img.width / self.w, img.height / h) * min(1.0, size)
        pic = self.window(img, cx, max(0.0, (y - up) / img.height) + h * s / 2 / img.height, size, self.w, h)
        out = Image.new("RGB", (self.w, self.h))
        out.paste(pic, (0, drop))
        # above the photo only its background goes on: the thin top edge, stretched and very soft (a mirrored head would be a dark blob)
        rim = np.asarray(pic.crop((0, 0, self.w, 10)).resize((40, 1), Image.BOX), dtype=np.float32)[0].copy()
        mid = 0.5 + (head[0] - cx) * img.width / (self.w * s)
        half = 0.62 * head[2] * img.height / (self.w * s)
        a, b = int(40 * (mid - half)), int(40 * (mid + half)) + 1
        left, right = rim[max(0, a - 1)] if a > 0 else None, rim[min(39, b)] if b < 40 else None
        if left is not None or right is not None:            # the colour of the head itself does not go on above it
            left, right = (right if left is None else left), (left if right is None else right)
            for c in range(max(0, a), min(40, b)):
                q = (c - a) / max(1, b - a)
                rim[c] = left * (1 - q) + right * q
        rim = Image.fromarray(rim[None].clip(0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(4))
        out.paste(rim.resize((self.w, drop), Image.BICUBIC), (0, 0))
        # the seam melts away over a few lines
        q = min(56, h)
        soft = pic.crop((0, 0, self.w, q)).filter(ImageFilter.GaussianBlur(14))
        ramp = Image.linear_gradient("L").resize((self.w, q)).transpose(Image.FLIP_TOP_BOTTOM)
        out.paste(soft, (0, drop), ramp)
        return out

    def picture(self, key, img: Image.Image, shot: Shot, loc: float, k: float) -> Image.Image:
        """loc = 0..1 of the shot, k = the same eased like a camera that moves at once and then glides."""
        i = self.look(key, img)
        x, face = i["x"], i["face"]
        side = 1 if shot.turn % 2 else -1
        # eyes in the upper third; without a face the middle of the photo (a head sits above the coloured clothes that `subject` finds)
        eye = lambda size: face[1] + 0.13 * size if face else 0.47
        if shot.kind == "wide" and img.width / img.height > 1.15:
            return self.wide(key, img, i, k)
        if shot.kind == "travel" and abs(i["far"] - x) > 0.18:
            # never faster than about half a frame per shot; a known subject is in the picture from the first frame of the travel on
            reach = min(abs(i["far"] - x), (0.3 if i["head"] or i["spot"] else 0.62) * i["share"])
            x0 = x + math.copysign(reach, i["far"] - x)
            # stays inside the photo from the first frame on, otherwise the move would stand still at the edge
            lo, hi = i["share"] * 0.47, 1 - i["share"] * 0.47
            x0, x1 = (min(max(q, lo), hi) if lo < hi else 0.5 for q in (x0, x))
            return self.framed(img, i, x0 + (x1 - x0) * _smooth(0.04 + 0.96 * loc), eye(0.94), 0.94)
        if shot.kind in ("close", "travel"):
            # not closer than the photo has pixels for
            floor = max(0.62, min(0.9, 400 / max(1.0, min(img.width, img.height * self.w / self.h))))
            want = min(0.86 if face[2] < 0.3 else 0.97, max(floor, face[2] * 2.9)) if face else max(floor, 0.68)
            if face and not i["alone"]:                      # never a close-up of somebody who may only stand next to the person in the news
                want = 0.88
            cx = x if face or i["spot"] or shot.kind == "travel" else (x + i["far"]) / 2
            if i["head"] and not face:                       # a head we are not sure of: keep it whole, do not go close
                want, cx = 0.92, x
            return self.framed(img, i, cx, eye(want) if face else min(0.56, max(0.42, i["spot"][1] - 0.14)) if i["spot"] else 0.44, want * (1.06 - 0.06 * k))
        z0, z1 = (0.99, 0.90) if side < 0 else (0.90, 0.99)
        z = z0 + (z1 - z0) * k
        return self.framed(img, i, x + side * 0.012 * (k - 0.5), eye(z), z)

    def wide(self, key, img, i, k):
        """The whole scene: nearly the full width of the press photo, sharp, on its own soft enlargement."""
        w, h = self.w, self.h
        ph = int(min(800, w * img.height / img.width * 1.32))
        if key not in self.soft:
            bg = self.window(img, i["x"], 0.45, 0.9, w // 10, h // 10)
            bg = bg.filter(ImageFilter.GaussianBlur(5)).resize((w, h), Image.BILINEAR)
            self.soft[key] = Image.blend(bg, Image.new("RGB", (w, h), (10, 11, 15)), 0.42)
        out = self.soft[key].copy()
        y = 226
        out.paste((236, 236, 240), (0, y - 5, w, y + ph + 5))
        out.paste(self.window(img, i["x"], 0.45, 1 - 0.05 * k, w, ph), (0, y))
        return out

    PANES = ((206, 522), (740, 522))       # y and height of the two pictures of a duo: below the logo bar, above the captions

    def duo(self, a, b, h: int, loc: float, k: float) -> Image.Image:
        """Two photos of the story, one above the other, drifting against each other. a, b = (key, image); h = height of the frame."""
        key = ("duo", a[0], b[0])
        if key not in self.soft:
            i = self.look(*a)
            bg = self.window(a[1], i["x"], 0.45, 0.9, self.w // 12, h // 12).filter(ImageFilter.GaussianBlur(6)).resize((self.w, h), Image.BILINEAR)
            self.soft[key] = Image.blend(bg, Image.new("RGB", (self.w, h), (10, 11, 15)), 0.6)
        out = self.soft[key].copy()
        for n, ((key, img), (y, ph)) in enumerate(zip((a, b), self.PANES)):
            i = self.look(key, img)
            size = 0.90 + 0.06 * (k if n else 1 - k)
            s = min(img.width / self.w, img.height / ph) * size
            sh = ph * s / img.height                          # share of the photo's height that the pane shows
            cy = 0.46
            if i["head"]:                                     # hair inside, eyes in the upper half
                hair = i["head"][1] - 0.78 * i["head"][2]
                cy = min(i["head"][1] + 0.12 * sh, hair - 0.03 + sh / 2)
            drift = 0.02 * (loc - 0.5) * (1 if n else -1)
            enter = 0 if not n else int((1 - _smooth(min(1.0, 0.12 + loc * 5))) * self.w)      # the second one slides in
            pic = self.window(img, i["x"] + drift, cy, size, self.w, ph)
            out.paste((236, 236, 240), (enter, y - 5, self.w, y + ph + 5))
            out.paste(pic, (enter, y))
        return out

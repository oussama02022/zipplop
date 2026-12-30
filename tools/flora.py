"""Painting brushes for the environments: foliage, wood, rock, ice and light.

A Canvas is addressed in world units: x to the right, y upwards from the platform surface.
The key light comes from the upper right. Canvases that tile draw every shape three times.
"""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2

def rgb(h): return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def clamp(v, lo=0.0, hi=1.0): return max(lo, min(hi, v))

def ramp(dark, mid, light, n=9):
    """Shades from deep shadow to highlight."""
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(mix(dark, mid, t * 2) if t < 0.5 else mix(mid, light, t * 2 - 1))
    return tuple(out)

# ---------------------------------------------------------------- brush stamps

_stamps = {}

def _stamp(kind, color, length, angle):
    key = (kind, color, length, angle)
    if key not in _stamps:
        s = length * 3
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        c, hi, lo = s / 2, mix(color, (255, 255, 255), 0.13), mix(color, (0, 0, 0), 0.2)
        half = s * 0.46
        if kind == "leaf":
            wide = half * 0.46
            top = [(c - half + 2 * half * t, c - wide * math.sin(math.pi * t) ** 0.8) for t in (i / 10 for i in range(11))]
            bottom = [(x, 2 * c - y) for x, y in top]
            d.polygon(top + bottom[::-1], fill=color + (255,))
            d.polygon(top + [(c + half, c), (c - half, c)], fill=hi + (255,))
            d.line([(c - half, c), (c + half * 0.8, c)], fill=lo + (255,), width=max(1, s // 22))
        elif kind == "needle":
            for off, col in ((-0.2, hi), (0.0, color), (0.2, lo)):
                d.polygon([(c - half, c + off * half * 0.3), (c, c + off * half - half * 0.09),
                           (c + half, c + off * half * 1.6), (c, c + off * half + half * 0.09)], fill=col + (255,))
        else:  # dab: a soft-edged brush mark
            d.ellipse([c - half, c - half * 0.6, c + half, c + half * 0.6], fill=color + (255,))
            d.ellipse([c - half * 0.5, c - half * 0.5, c + half * 0.75, c + half * 0.1], fill=hi + (150,))
        img = img.rotate(angle, Image.BICUBIC)
        _stamps[key] = img.resize((max(2, length), max(2, length)), Image.LANCZOS)
    return _stamps[key]

# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, px_w, px_h, units_w, bottom, tiles=True):
        self.out_size = (px_w, px_h)
        self.w, self.h = px_w * SS, px_h * SS
        self.s = self.w / units_w
        self.units_w, self.bottom = units_w, bottom
        self.top = bottom + self.h / self.s
        self.tiles = tiles
        self.img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def p(self, x, y): return (x * self.s, (self.top - y) * self.s)

    def _offsets(self):
        return (-self.w, 0, self.w) if self.tiles else (0,)

    def polygon(self, pts, color, alpha=255):
        pix = [self.p(x, y) for x, y in pts]
        lo, hi = min(p[0] for p in pix), max(p[0] for p in pix)
        for o in self._offsets():
            if hi + o < 0 or lo + o > self.w: continue
            shifted = [(x + o, y) for x, y in pix]
            if alpha >= 255: self.d.polygon(shifted, fill=color + (255,))
            else: self._blend(shifted, color + (alpha,))

    def _blend(self, pix, fill):
        xs, ys = [p[0] for p in pix], [p[1] for p in pix]
        x0, y0 = int(min(xs)) - 1, int(min(ys)) - 1
        tile = Image.new("RGBA", (int(max(xs)) - x0 + 2, int(max(ys)) - y0 + 2), (0, 0, 0, 0))
        ImageDraw.Draw(tile).polygon([(x - x0, y - y0) for x, y in pix], fill=fill)
        self.paste(tile, x0, y0)

    def line(self, pts, color, width):
        pix = [self.p(x, y) for x, y in pts]
        for o in self._offsets():
            self.d.line([(x + o, y) for x, y in pix], fill=color + (255,), width=max(1, int(width * self.s)), joint="curve")

    def ellipse(self, x, y, rx, ry, color, alpha=255):
        self.polygon([(x + rx * math.cos(a), y + ry * math.sin(a)) for a in (i * math.pi / 12 for i in range(24))], color, alpha)

    def paste(self, src, x, y):
        """Alpha composite at pixel position, clipped at the edges."""
        if x >= self.w or y >= self.h or x + src.width <= 0 or y + src.height <= 0: return
        self.img.alpha_composite(src, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))

    def stamp(self, kind, color, x, y, length, angle):
        px, py = self.p(x, y)
        length = max(3, int(round(length * self.s / 3)) * 3)
        img = _stamp(kind, color, length, int(round(angle / 20.0)) * 20 % 360)
        for o in self._offsets():
            self.paste(img, int(px + o - img.width / 2), int(py - img.height / 2))

    def glow(self, x, y, radius, color, strength):
        r = int(radius * self.s)
        if r < 2: return
        yy, xx = np.mgrid[-r:r, -r:r].astype(np.float32)
        a = np.clip(1 - np.hypot(xx, yy) / r, 0, 1) ** 2 * strength * 255
        tile = np.zeros((2 * r, 2 * r, 4), np.uint8); tile[..., :3] = color; tile[..., 3] = a.astype(np.uint8)
        tile = Image.fromarray(tile, "RGBA")
        px, py = self.p(x, y)
        for o in self._offsets(): self.paste(tile, int(px + o - r), int(py - r))

    def take(self):
        """Returns what was painted and starts a fresh sheet, so depths can be toned separately."""
        img = self.img
        self.img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        return img

    def depth(self, sheets):
        """sheets: (image, fog colour, fog amount), back to front."""
        base = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        for img, fog, amount in sheets:
            if amount > 0:
                a = np.array(img)
                a[..., :3] = (a[..., :3] * (1 - amount) + np.array(fog, np.float32) * amount).astype(np.uint8)
                img = Image.fromarray(a, "RGBA")
            base.alpha_composite(img)
        self.img, self.d = base, ImageDraw.Draw(base)

# ---------------------------------------------------------------- ground and rock

def ridge(c, rng, base, amp, rough=0.12, sharp=False):
    """A tileable skyline: returns a function of x."""
    waves = [(rng.randint(1, 3), rng.random() * 6.28, 1.0), (rng.randint(4, 7), rng.random() * 6.28, 0.45),
             (rng.randint(13, 23), rng.random() * 6.28, rough)]
    def y(x):
        v = 0
        for f, ph, k in waves:
            s = math.sin(2 * math.pi * f * x / c.units_w + ph)
            v += k * ((1 - 2 * abs(s)) if sharp else s)
        return base + amp * v
    return y

def ground(c, y, top_color, bottom_color, depth=170):
    """Filled land below a skyline, shading downwards."""
    n = 260
    xs = [c.units_w * i / n for i in range(n + 1)]
    mask = Image.new("L", (c.w, c.h), 0)
    ImageDraw.Draw(mask).polygon([c.p(x, y(x)) for x in xs] + [(c.w, c.h), (0, c.h)], fill=255)
    first = c.p(0, max(y(x) for x in xs))[1]
    t = np.clip((np.arange(c.h) - first) / (depth * c.s), 0, 1)[:, None]
    col = (np.array(top_color) * (1 - t) + np.array(bottom_color) * t).astype(np.uint8)
    img = Image.fromarray(np.repeat(col[:, None, :], c.w, axis=1), "RGB").convert("RGBA")
    img.putalpha(mask)
    c.img.alpha_composite(img)

def rock(c, rng, x, base, w, h, dark, light, cover=None):
    """A faceted boulder, optionally wearing moss or snow."""
    n = 9
    outline = []
    for i in range(n + 1):
        a = math.pi * i / n
        k = rng.uniform(0.82, 1.12)
        outline.append((x - math.cos(a) * w / 2 * k, base + math.sin(a) ** 0.7 * h * k))
    outline = [(x - w / 2, base - 8)] + outline + [(x + w / 2, base - 8)]
    c.polygon(outline, mix(dark, light, 0.3))
    peak = (x + w * 0.08, base + h * 0.55)
    for i in range(1, len(outline) - 2):
        a, b = outline[i], outline[i + 1]
        lit = clamp(0.5 + ((a[0] + b[0]) / 2 - x) / w * 1.1 + ((a[1] + b[1]) / 2 - base) / h * 0.45 - 0.2)
        c.polygon([a, b, peak], mix(dark, light, lit * rng.uniform(0.85, 1.0)))
    for _ in range(int(w * h / 55)):
        u, v = rng.uniform(-0.46, 0.46), rng.random()
        if v > (1 - (u * 2) ** 2) * 0.82 + 0.05: continue
        lit = clamp(0.42 + u * 0.8 + v * 0.45 - 0.2 + rng.uniform(-0.2, 0.2))
        c.stamp("dab", mix(dark, light, lit), x + u * w, base + v * h, rng.uniform(5, 13), rng.uniform(-30, 30))
    for _ in range(int(w / 26) + 1):
        px, py = x + rng.uniform(-0.3, 0.3) * w, base + rng.uniform(0.3, 0.75) * h
        pts = [(px, py)]
        for k in range(3): pts.append((pts[-1][0] + rng.uniform(-8, 8), pts[-1][1] - rng.uniform(5, 13)))
        c.line(pts, mix(dark, (0, 0, 0), 0.2), 1.4)
    if cover:
        for i in range(int(w * 0.9)):
            u = rng.uniform(-0.45, 0.45)
            top = base + h * (1 - (u * 2) ** 2 * 0.62)
            drop = rng.random() ** 2 * h * 0.3
            shade = cover[int(clamp(0.75 - drop / h * 2 + u * 0.5 + rng.uniform(-0.2, 0.2)) * (len(cover) - 1))]
            c.stamp("dab", shade, x + u * w, top - drop, rng.uniform(6, 13), rng.uniform(-25, 25))

# ---------------------------------------------------------------- foliage

def clump(c, rng, x, y, rx, ry, shades, leaf=13, kind="leaf", density=1.0):
    """A mass of leaves: dark underside first, lit leaves towards the upper right."""
    n = int(rx * ry / (leaf * leaf) * 9 * density) + 12
    dabs = []
    for _ in range(int(n * 0.35)):
        a, r = rng.random() * 6.283, math.sqrt(rng.random()) * 0.8
        dabs.append((rng.uniform(0.0, 0.22), x + math.cos(a) * r * rx, y + math.sin(a) * r * ry, leaf * 1.7, "dab"))
    for _ in range(n):
        a, r = rng.random() * 6.283, math.sqrt(rng.random())
        px, py = x + math.cos(a) * r * rx, y + math.sin(a) * r * ry
        lit = clamp(0.46 + (py - y) / ry * 0.42 + (px - x) / rx * 0.2 + rng.uniform(-0.17, 0.17))
        dabs.append((lit, px, py, leaf * rng.uniform(0.75, 1.3), kind))
    for lit, px, py, size, k in sorted(dabs, key=lambda d: d[0]):
        angle = math.degrees(math.atan2(py - y, px - x)) + rng.uniform(-50, 50)
        c.stamp(k, shades[int(lit * (len(shades) - 1))], px, py, size, angle)

def trunk(c, rng, x, base, height, width, dark, light, lean=0.0, roots=True):
    """A tapering trunk with bark strokes, a lit right side and spreading roots."""
    steps = 14
    def centre(t): return x + lean * t * t * height + math.sin(t * 5 + x) * width * 0.12
    def half(t): return width / 2 * (1 - 0.55 * t) + (width * 0.45 * max(0, 0.14 - t) / 0.14 if roots else 0)
    ts = [i / steps for i in range(steps + 1)]
    for lo, hi, shade in ((-1.0, 1.0, 0.18), (-0.25, 1.0, 0.45), (0.45, 1.0, 0.78)):
        left = [(centre(t) + lo * half(t), base + t * height) for t in ts]
        right = [(centre(t) + hi * half(t), base + t * height) for t in ts]
        c.polygon(left + right[::-1], mix(dark, light, shade))
    for _ in range(int(height * width / 260) + 6):
        t, u = rng.random() * 0.92, rng.uniform(-0.85, 0.85)
        px, py = centre(t) + u * half(t), base + t * height
        col = mix(dark, light, clamp(0.3 + u * 0.4 + rng.uniform(-0.3, 0.15)))
        c.line([(px, py), (px + rng.uniform(-2, 2), py + rng.uniform(8, 26))], col, rng.uniform(1.2, 2.6))
    if roots:
        for side in (-1, 1, -1, 1):
            length = width * rng.uniform(0.7, 1.7)
            root = [(x + side * width * 0.3, base + width * 0.45), (x + side * length * 0.7, base + rng.uniform(2, 10)),
                    (x + side * length * 1.15, base - 12)]
            c.line(root, mix(dark, light, 0.2 if side < 0 else 0.5), width * 0.16)

def branch(c, x0, y0, x1, y1, color, width, bend=0.25):
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 + abs(x1 - x0) * bend
    pts = [((1 - t) ** 2 * x0 + 2 * t * (1 - t) * mx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * my + t * t * y1)
           for t in (i / 8 for i in range(9))]
    for i in range(8): c.line(pts[i:i + 2], color, width * (1 - 0.6 * i / 8))
    return pts

def broadleaf(c, rng, x, base, height, wood_dark, wood_light, shades, leaf=14):
    width = height * rng.uniform(0.08, 0.12)
    trunk(c, rng, x, base, height * 0.68, width, wood_dark, wood_light, rng.uniform(-0.08, 0.08))
    tips = []
    for side, at, reach in ((-1, 0.38, 0.3), (1, 0.45, 0.32), (-1, 0.58, 0.2), (1, 0.6, 0.18)):
        tip = (x + side * height * reach, base + height * (at + 0.22))
        branch(c, x, base + height * at, *tip, mix(wood_dark, wood_light, 0.35), width * 0.42)
        tips.append(tip)
    crowns = [(tips[0], 0.2), (tips[1], 0.21), ((x, base + height * 0.86), 0.26), (tips[2], 0.17), (tips[3], 0.16),
              ((x + rng.uniform(-0.1, 0.1) * height, base + height * 0.72), 0.18)]
    for (cx, cy), r in sorted(crowns, key=lambda cr: cr[0][1]):
        clump(c, rng, cx, cy, height * r * 1.05, height * r * 0.72, shades, leaf)

def pine(c, rng, x, base, height, wood, shades, snow=None, spread=0.25):
    """Drooping tiers of needles; snow rests on each tier."""
    c.polygon([(x - height * 0.03, base - 8), (x - height * 0.006, base + height * 0.99),
               (x + height * 0.006, base + height * 0.99), (x + height * 0.03, base - 8)], wood)
    tiers = max(6, int(height / 30))
    for i in range(tiers):
        t = i / tiers
        y = base + height * (0.12 + 0.86 * t)
        half = height * spread * (1 - t) ** 0.85 + height * 0.035
        drop = half * 0.34
        for j in range(int(half * 1.3) + 10):
            u = rng.uniform(-1, 1)
            px, py = x + u * half, y - abs(u) * drop + rng.uniform(-4, 9) * (1 - abs(u) * 0.4)
            lit = clamp(0.42 + u * 0.34 + (py - y) / 30 + rng.uniform(-0.2, 0.2))
            c.stamp("needle", shades[int(lit * (len(shades) - 1))], px, py, rng.uniform(13, 22) * (0.75 + 0.5 * (1 - t)),
                    -u * 34 + rng.uniform(-14, 14) + (180 if u < 0 else 0))
        if snow:
            top, under = [], []
            for k in range(13):
                u = -0.86 + 1.72 * k / 12
                sy = y - abs(u) * drop + 5 + (1 - u * u) * half * 0.15
                top.append((x + u * half, sy + rng.uniform(1, 5)))
                under.append((x + u * half, sy - 4 - rng.uniform(0, 6) * (k % 2)))
            c.polygon(top + under[::-1], snow[1])
            c.polygon([(px, py - 1) for px, py in top[5:]] + [(px, py + 3) for px, py in under[5:]][::-1], snow[2])
            c.polygon([(px, py - 2) for px, py in under] + [(px, py + 1) for px, py in under][::-1], snow[0])
    for k in range(14):  # the leading shoot
        t = k / 14
        for side in (-1, 1):
            c.stamp("needle", shades[5 if side > 0 else 3], x + side * 6 * (1 - t), base + height * (0.9 + 0.11 * t),
                    18 * (1 - t * 0.6), -30 if side > 0 else 210)

def fern(c, rng, x, base, size, shades, fronds=9):
    for i in range(fronds):
        a = math.radians(20 + 140 * i / max(1, fronds - 1) + rng.uniform(-9, 9))
        length = size * rng.uniform(0.7, 1.1)
        pts = []
        for k in range(12):
            t = k / 11
            pts.append((x + math.cos(a) * length * t, base + math.sin(a) * length * t - length * 0.42 * t * t))
        shade = clamp(0.35 + math.cos(a) * 0.3 + rng.uniform(-0.1, 0.25))
        c.line(pts, shades[int(shade * 5)], size * 0.022)
        for k in range(1, 11):
            (px, py), (qx, qy) = pts[k], pts[k + 1]
            heading = math.degrees(math.atan2(qy - py, qx - px))
            s = size * 0.2 * (1 - k / 13)
            for side in (-1, 1):
                ang = heading + side * 58
                c.stamp("leaf", shades[int(clamp(shade + side * 0.12 + k / 40) * (len(shades) - 1))],
                        px + math.cos(math.radians(ang)) * s * 0.45, py + math.sin(math.radians(ang)) * s * 0.45, s, ang)

def grass(c, rng, x, base, height, shades, blades=14, spread=16):
    for _ in range(blades):
        px = x + rng.uniform(-spread, spread)
        h = height * rng.uniform(0.45, 1.0)
        bend = rng.uniform(-0.45, 0.45) * h
        col = shades[int(clamp(rng.random() * 0.7 + (px - x) / spread * 0.2 + 0.2) * (len(shades) - 1))]
        w = max(1.2, height * 0.045)
        c.polygon([(px - w, base - 4), (px + bend * 0.35, base + h * 0.65), (px + bend, base + h), (px + bend * 0.35 + w * 0.8, base + h * 0.55),
                   (px + w, base - 4)], col)

def flower(c, rng, x, base, height, petal, heart, stem, size=8):
    tip = (x + rng.uniform(-7, 7), base + height)
    c.line([(x, base - 4), ((x + tip[0]) / 2 + rng.uniform(-5, 5), base + height * 0.55), tip], stem, 2)
    c.stamp("leaf", stem, x + 6, base + height * 0.35, 13, 30)
    for k in range(6):
        a = k * 60 + rng.uniform(-12, 12)
        c.stamp("leaf", mix(petal, (0, 0, 0), 0.16 if 180 < a % 360 else 0), tip[0] + math.cos(math.radians(a)) * size * 0.55,
                tip[1] + math.sin(math.radians(a)) * size * 0.45, size * 1.25, a)
    c.ellipse(tip[0], tip[1], size * 0.3, size * 0.27, heart)

def mushroom(c, rng, x, base, height, cap, stem=(236, 222, 196), lean=0.0, glow=None, spots=(255, 244, 222)):
    r = height * 0.52
    top = (x + lean * height, base + height * 0.72)
    if glow: c.glow(top[0], top[1], r * 1.5, glow, 0.45)
    sw = height * 0.11
    c.polygon([(x - sw * 1.35, base - 4), (top[0] - sw * 0.8, top[1]), (top[0] + sw * 0.8, top[1]), (x + sw * 1.35, base - 4)], mix(stem, (60, 40, 60), 0.3))
    c.polygon([(x, base - 4), (top[0], top[1]), (top[0] + sw * 0.8, top[1]), (x + sw * 1.35, base - 4)], stem)
    def dome(k, dx, dy, color):
        pts = [(top[0] + dx + math.cos(a) * r * k, top[1] + dy + math.sin(a) * r * 0.82 * k) for a in (math.pi * i / 16 for i in range(17))]
        pts += [(top[0] + dx - r * k * 0.5, top[1] + dy - r * 0.12 * k), (top[0] + dx + r * k * 0.5, top[1] + dy - r * 0.12 * k)][::1]
        c.polygon(pts, color)
    for _ in range(int(height / 3) + 5):
        t, u = rng.random() * 0.9, rng.uniform(-0.8, 0.8)
        px, py = x + (top[0] - x) * t + u * sw, base + (top[1] - base) * t
        c.line([(px, py), (px + rng.uniform(-2, 2), py + height * rng.uniform(0.05, 0.14))],
               mix(stem, (70, 44, 70) if u < 0.1 else (255, 255, 246), rng.uniform(0.15, 0.4)), max(0.8, height * 0.012))
    c.ellipse(top[0], top[1], r * 0.98, r * 0.17, mix(stem, cap, 0.35))
    for k in range(-5, 6):
        c.line([(top[0] + k * r * 0.16, top[1] - r * 0.1 * (1 - abs(k) / 7)), (top[0] + k * r * 0.07, top[1] + r * 0.05)], mix(stem, cap, 0.65), 1.2)
    for i in range(9):  # soft volume, from shadow to light
        t = i / 8
        col = mix(mix(cap, (30, 0, 50), 0.45), mix(cap, (255, 240, 220), 0.3), t)
        dome(1.0 - 0.72 * t, r * 0.34 * t, r * 0.3 * t, col)
    for _ in range(int(r * 2.2)):
        a, k = rng.uniform(0.12, 3.0), math.sqrt(rng.random()) * 0.92
        light = clamp(0.5 + math.cos(a) * k * 0.5 + math.sin(a) * k * 0.3)
        col = mix(mix(cap, (30, 0, 50), 0.4), mix(cap, (255, 236, 210), 0.35), clamp(light + rng.uniform(-0.25, 0.25)))
        c.stamp("dab", col, top[0] + math.cos(a) * r * k, top[1] + math.sin(a) * r * 0.78 * k, max(3, r * rng.uniform(0.1, 0.22)), math.degrees(a) + 90)
    for _ in range(7):
        a, k = rng.uniform(0.35, 2.8), rng.uniform(0.35, 0.82)
        c.ellipse(top[0] + math.cos(a) * r * k, top[1] + math.sin(a) * r * 0.8 * k, r * rng.uniform(0.05, 0.12), r * rng.uniform(0.04, 0.08), spots)

def vine(c, rng, x, top, length, shades, leaf=12, bloom=None):
    pts, px = [], x
    steps = int(length / 9) + 2
    for i in range(steps):
        px = x + math.sin(i * 0.35 + x) * 9 + math.sin(i * 0.13) * 6
        pts.append((px, top - i * length / steps))
    c.line(pts, shades[2], 2.6)
    for i, (px, py) in enumerate(pts[1:]):
        side = -1 if i % 2 else 1
        s = leaf * (1.1 - 0.5 * i / steps) * rng.uniform(0.8, 1.2)
        c.stamp("leaf", shades[int(clamp(0.45 + side * 0.22 + rng.uniform(-0.2, 0.25)) * (len(shades) - 1))],
                px + side * s * 0.42, py, s, -38 if side > 0 else 218)
        if bloom and rng.random() < 0.09:
            for k in range(5):
                c.stamp("dab", bloom, px + math.cos(k * 1.257) * 4, py + math.sin(k * 1.257) * 4, 7, k * 72)
            c.ellipse(px, py, 2, 2, (255, 230, 130))

def crystal(c, rng, x, base, height, width, tilt=0.0, shades=((92, 140, 196), (158, 208, 240), (232, 250, 255))):
    """A faceted spike of ice."""
    tip = (x + tilt * height, base + height)
    shoulder = 0.68
    l = (x - width / 2 + tilt * height * shoulder, base + height * shoulder)
    r = (x + width / 2 + tilt * height * shoulder, base + height * shoulder * rng.uniform(0.95, 1.1))
    mid = (x + width * 0.06 + tilt * height * shoulder, base + height * (shoulder + 0.07))
    c.polygon([(x - width * 0.45, base - 6), l, tip, mid, (x + width * 0.06, base - 6)], shades[0])
    c.polygon([(x + width * 0.06, base - 6), mid, tip, r, (x + width * 0.45, base - 6)], shades[1])
    c.polygon([mid, tip, r], shades[2])
    c.line([(x + width * 0.06, base), mid, tip], shades[2], 1.6)
    c.line([(x + width * 0.3, base + height * 0.1), (r[0] - width * 0.14, r[1] - height * 0.14)], shades[2], 1.2)

def icicle(c, rng, x, top, length, width):
    c.polygon([(x - width / 2, top), (x + width / 2, top), (x + rng.uniform(-1, 1), top - length)], (176, 214, 246), 225)
    c.polygon([(x + width * 0.05, top), (x + width / 2, top), (x + rng.uniform(-1, 1), top - length)], (238, 250, 255), 235)

def drift(c, rng, y, shades, sparkle=True):
    """Soft snow banks below a skyline, with blue hollows."""
    ground(c, y, shades[2], shades[0], 120)
    for _ in range(int(c.units_w / 24)):
        x = rng.uniform(0, c.units_w); w = rng.uniform(50, 130)
        yy = y(x) - rng.uniform(4, 55)
        c.ellipse(x - w * 0.08, yy - 6, w / 2, w * 0.1, shades[1], 120)
        c.ellipse(x + w * 0.06, yy, w * 0.42, w * 0.085, shades[2], 190)
    if sparkle:
        for _ in range(int(c.units_w / 3)):
            x = rng.uniform(0, c.units_w)
            c.ellipse(x, y(x) - rng.random() ** 2 * 80, 1.1, 1.1, (255, 255, 255))

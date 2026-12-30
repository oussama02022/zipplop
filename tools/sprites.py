"""Paints the hero, platforms, pickups and effects into one atlas (original art, generated).

Sizes are 2 px per world unit or better. The key light comes from the upper right,
matching the painted sun. See docs/VISUAL_ART_DIRECTION.md.
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ATLAS_W, ATLAS_H = 2048, 1024
PAD = 6
SS = 4  # supersampling for smooth edges
LIGHT = np.array([0.55, -0.65, 0.52])  # upper right, towards the viewer (image y points down)
LIGHT = LIGHT / np.linalg.norm(LIGHT)

def rgb(h): return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def rgba(c, a=255): return tuple(c) + (a,)
def clamp(v, lo=0.0, hi=1.0): return max(lo, min(hi, v))

def from_array(color, alpha):
    a = np.dstack([np.clip(color, 0, 255), np.clip(alpha, 0, 1) * 255])
    return Image.fromarray(a.astype(np.uint8), "RGBA")

def flat(color, alpha):
    return from_array(np.ones(alpha.shape + (3,)) * np.array(color), alpha)

def grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return x + 0.5, y + 0.5

def canvas(w, h):
    img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)

def down(img):
    # premultiplied resize, so edges keep their colour
    return img.convert("RGBa").resize((img.width // SS, img.height // SS), Image.LANCZOS).convert("RGBA")

def S(*v): return [n * SS for n in v]

def ellipse(d, cx, cy, rx, ry, fill): d.ellipse(S(cx - rx, cy - ry, cx + rx, cy + ry), fill=fill)
def poly(d, pts, fill): d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill)
def line(d, pts, fill, width): d.line([(x * SS, y * SS) for x, y in pts], fill=fill, width=int(width * SS), joint="curve")

# ---------------------------------------------------------------- hero

def jelly_shape(x, y, s=128):
    """Signed 'radius' of a squat droplet: below 1 is inside."""
    u = (x - s / 2) / (s / 2 - 3)
    v = (y - s / 2) / (s / 2 - 3)
    # rounder top, flatter and slightly wider bottom
    ry = np.where(v > 0, 1.0 - 0.07 * u * u, 1.0)
    p = np.where(v > 0, 2.6, 2.05)
    return (np.abs(u) ** p + np.abs(v / ry) ** p) ** (1 / p), u, v

def jelly_body():
    """Grey, tinted per skin in the game: translucent gummy shading."""
    x, y = grid(128, 128)
    r, u, v = jelly_shape(x, y)
    base = 0.80 - 0.16 * np.clip((-u * 0.6 + v * 0.3), 0, 1) - 0.06 * v
    # light passes through and pools opposite the key light
    pool = np.exp(-(((u + 0.22) / 0.55) ** 2 + ((v - 0.56) / 0.30) ** 2)) * 0.34
    core = np.exp(-(((u + 0.05) / 0.6) ** 2 + ((v + 0.05) / 0.55) ** 2)) * 0.06
    edge = np.clip((r - 0.70) / 0.28, 0, 1) ** 1.6 * 0.36
    rim = np.clip((r - 0.86) / 0.12, 0, 1) * np.clip(u * 0.8 - v * 0.6, 0, 1) * 0.5
    g = (base + pool - core - edge + rim) * 255
    alpha = np.clip((1 - r) * 62, 0, 1)
    return from_array(np.dstack([g, g, g]), alpha)

def jelly_gloss():
    """White highlights and inner bubbles, never tinted."""
    x, y = grid(128, 128)
    r, u, v = jelly_shape(x, y)
    def blob(cx, cy, rx, ry, angle, sharp=2.0):
        c, s = math.cos(angle), math.sin(angle)
        du, dv = u - cx, v - cy
        return np.exp(-(((du * c + dv * s) / rx) ** 2 + ((-du * s + dv * c) / ry) ** 2) ** sharp)
    a = blob(0.36, -0.55, 0.25, 0.13, 0.55, 3) * 0.95
    a += blob(0.63, -0.28, 0.07, 0.07, 0, 3) * 0.9
    a += blob(-0.55, 0.50, 0.20, 0.06, 0.72, 2) * 0.35
    # crescent of reflected light under the top edge
    a += np.clip(1 - np.abs(r - 0.90) / 0.045, 0, 1) * np.clip(u * 0.55 - v * 0.85, 0, 1) * 0.55
    for cx, cy, br in ((-0.52, 0.10, 0.075), (-0.34, 0.66, 0.045), (0.55, 0.50, 0.055)):
        d = np.hypot(u - cx, v - cy) / br
        a += np.clip(1 - np.abs(d - 0.8) / 0.3, 0, 1) * 0.35 + blob(cx + br * 0.3, cy - br * 0.35, br * 0.3, br * 0.3, 0) * 0.6
    return flat((255, 255, 255), np.clip(a, 0, 1) * np.clip((1 - r) * 40, 0, 1))

def tuft():
    """The curled tip on the head: Zipplop's signature. Grey, tinted like the body."""
    img, d = canvas(64, 64)
    pts = []
    for i in range(41):  # a tapering curl from the head up and over to the right
        t = i / 40
        x = (1 - t) ** 3 * 28 + 3 * (1 - t) ** 2 * t * 20 + 3 * (1 - t) * t * t * 34 + t ** 3 * 50
        y = (1 - t) ** 3 * 62 + 3 * (1 - t) ** 2 * t * 24 + 3 * (1 - t) * t * t * 2 + t ** 3 * 22
        pts.append((x, y, 13 * (1 - t) + 4.5 * t))
    for x, y, r in pts: ellipse(d, x, y, r, r, (150, 150, 150, 255))
    for x, y, r in pts: ellipse(d, x + r * 0.22, y - r * 0.22, r * 0.72, r * 0.72, (205, 205, 205, 255))
    for x, y, r in pts[8:36]: ellipse(d, x + r * 0.45, y - r * 0.45, r * 0.22, r * 0.22, (250, 250, 250, 255))
    return down(img)

def eye():
    img, d = canvas(36, 44)
    ellipse(d, 18, 22, 17, 21, (40, 30, 50, 120))
    ellipse(d, 18, 21.5, 15.5, 19.5, (226, 232, 244, 255))
    ellipse(d, 19, 23, 13.5, 16.5, (255, 255, 255, 255))
    return down(img)

def pupil():
    img, d = canvas(24, 28)
    ellipse(d, 12, 14, 11, 13, (28, 20, 44, 255))
    ellipse(d, 12, 18, 7.5, 7, (74, 58, 116, 255))
    ellipse(d, 15.5, 8.5, 4.2, 4.6, (255, 255, 255, 255))
    ellipse(d, 8, 19, 2, 2, (255, 255, 255, 220))
    return down(img)

def stroke(w, h, paths, width, color=(34, 22, 44, 255)):
    img, d = canvas(w, h)
    for pts in paths:
        line(d, pts, color, width)
        for x, y in (pts[0], pts[-1]): ellipse(d, x, y, width / 2, width / 2, color)
    return down(img)

def eye_closed():
    return stroke(36, 44, [[(6, 22), (11, 26), (18, 28), (25, 26), (30, 22)]], 4.5)

def eye_dizzy():
    return stroke(36, 44, [[(7, 11), (29, 33)], [(29, 11), (7, 33)]], 5.5)

def mouth_smile():
    return stroke(40, 28, [[(9, 9), (14, 15), (20, 17), (26, 15), (31, 9)]], 4)

def mouth_grit():
    return stroke(40, 28, [[(10, 15), (16, 12), (24, 12), (30, 15)]], 4.5)

def mouth_open():
    img, d = canvas(40, 28)
    ellipse(d, 20, 14, 9, 11, (34, 22, 44, 255))
    ellipse(d, 20, 19, 6, 4.5, (240, 110, 130, 255))
    return down(img)

def cheek():
    x, y = grid(32, 20)
    a = np.exp(-(((x - 16) / 10) ** 2 + ((y - 10) / 6) ** 2) ** 1.4) * 0.6
    return flat((255, 92, 130), a)

# ---------------------------------------------------------------- platforms

# stone light, stone dark, mortar, vegetation dark, vegetation light
LOOKS = {
    "forest": ("b59a74", "5d4a45", "2c2028", "24602c", "b5da4c"),
    "sunset": ("cc8a68", "6b3848", "33162c", "8a2f2c", "ffb043"),
    "night":  ("6d7cb4", "29305c", "10132e", "17505c", "58c7b0"),
    "snow":   ("a9bfd6", "4f688c", "273a5c", "7fa3c8", "ffffff"),
}

def periodic_noise(w, h, cells_x, cells_y, seed):
    """Value noise that tiles in both directions."""
    r = np.random.default_rng(seed)
    g = (r.random((cells_y, cells_x)) * 255).astype(np.uint8)
    big = Image.fromarray(np.tile(g, (3, 3))).resize((w * 3, h * 3), Image.BICUBIC)
    return np.asarray(big.crop((w, h, w * 2, h * 2)), dtype=np.float32) / 255

def pillar(world, w, seed):
    """A stack of rounded boulders, tileable from top to bottom."""
    h = 512
    light, dark, mortar, veg_d, veg_l = map(rgb, LOOKS[world])
    rng = random.Random(f"{world}{seed}")
    x, y = grid(w, h)
    # the outline bulges gently and repeats with the tile
    side = lambda phase: 7 + 4 * np.sin(2 * np.pi * y / h * 3 + phase) + 3 * np.sin(2 * np.pi * y / h * 7 + phase * 2)
    left, right = side(rng.random() * 6), w - side(rng.random() * 6)
    color = np.ones((h, w, 3)) * np.array(mortar, np.float32)

    stones, top = [], 0.0
    heights = []
    while sum(heights) < h: heights.append(rng.uniform(58, 100))
    k = h / sum(heights)
    for row, sh in enumerate(heights):
        sh *= k
        if rng.random() < 0.55:
            cut = rng.uniform(0.32, 0.68) * w
            stones += [(0, top, cut, sh), (cut, top, w - cut, sh)]
        else:
            stones.append((0, top, w, sh))
        top += sh

    wobble_x = (periodic_noise(w, h, 6, 14, seed + 1) - 0.5) * 14
    wobble_y = (periodic_noise(w, h, 6, 14, seed + 2) - 0.5) * 14
    grain = periodic_noise(w, h, 24, 56, seed + 3) * 0.6 + periodic_noise(w, h, 60, 140, seed + 4) * 0.4
    for sx, sy, sw, sh in stones:
        cx, cy, hx, hy = sx + sw / 2, sy + sh / 2, sw / 2 - 2.5, sh / 2 - 2.5
        px = x + wobble_x - cx
        py = (y + wobble_y - cy + h / 2) % h - h / 2
        radius = min(20, hx, hy)
        qx, qy = np.abs(px) - (hx - radius), np.abs(py) - (hy - radius)
        dist = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius
        inside = dist < 0
        # bevel: normals lean outwards near the edge of each boulder
        t = np.clip(1 + dist / 17, 0, 1)
        nx = np.sign(px) * np.clip(np.abs(px) - (hx - 24), 0, None)
        ny = np.sign(py) * np.clip(np.abs(py) - (hy - 24), 0, None)
        ln = np.hypot(nx, ny) + 1e-5
        n = np.dstack([nx / ln * t, ny / ln * t, np.sqrt(np.clip(1 - (t * 0.93) ** 2, 0, 1))])
        lit = np.clip((n @ LIGHT - 0.1) * 1.25, 0, 1)[..., None]
        tone = rng.uniform(0.9, 1.1)
        stone = (np.array(dark) * (1 - lit) + np.array(light) * lit) * tone
        stone = stone * (0.84 + grain * 0.32)[..., None]
        color = np.where(inside[..., None], stone, color)

    # the column itself is round: bright towards the light, deep shadow on the far side
    u = np.clip((x - left) / (right - left), 0, 1)
    round_light = 0.58 + 0.56 * np.sin(np.clip(u * 0.82 + 0.02, 0, 1) * np.pi) ** 0.8 * (0.55 + 0.6 * u)
    color *= round_light[..., None]
    color += (np.clip((u - 0.9) / 0.1, 0, 1) * 55)[..., None] * np.array([1.0, 0.85, 0.6])
    alpha = np.clip(x - left + 0.5, 0, 1) * np.clip(right - x + 0.5, 0, 1)
    img = from_array(color, alpha)

    # cracks and clinging plants, drawn three times so they wrap
    deco = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(deco)
    cracks = [(rng.uniform(20, w - 20), rng.uniform(0, h)) for _ in range(7)]
    for cx, cy in cracks:
        pts = [(cx, cy)]
        for _ in range(rng.randint(2, 4)):
            pts.append((pts[-1][0] + rng.uniform(-9, 9), pts[-1][1] + rng.uniform(6, 14)))
        for off in (-h, 0, h):
            line(d, [(a, b + off) for a, b in pts], rgba(mortar, 190), 1.8)
            line(d, [(a + 1.5, b + off) for a, b in pts], rgba(light, 90), 1)
    for _ in range(3):
        mx, my = rng.choice([rng.uniform(8, w * 0.3), rng.uniform(w * 0.7, w - 8)]), rng.uniform(0, h)
        leaves = [(mx + rng.gauss(0, 10), my + rng.gauss(0, 14), rng.random()) for _ in range(38)]
        for off in (-h, 0, h):
            for a, b, t in sorted(leaves, key=lambda l: l[2]):
                ellipse(d, a, b + off, 5.5, 4, rgba(mix(veg_d, veg_l, t * 0.85)))
    deco = down(deco)
    deco.putalpha(Image.fromarray((np.asarray(deco.getchannel("A")) * alpha).astype(np.uint8)))
    img.alpha_composite(deco)
    return img

def cap(world, seed):
    """Platform top, 300x128 px. The walking surface is 34 px below the top edge."""
    w, h = 300, 128
    light, dark, mortar, veg_d, veg_l = map(rgb, LOOKS[world])
    rng = random.Random(f"cap{world}{seed}")
    img, d = canvas(w, h)
    surface = 34

    def lump(x, y, r, t):
        ellipse(d, x, y, r, r * 0.82, rgba(mix(veg_d, veg_l, clamp(t))))

    # shadow cast on the stone below
    for i in range(34):
        ellipse(d, 18 + i * 8, 68 + rng.uniform(-3, 5), 16, 12, rgba(mortar, 60))
    # drips and fringes hanging over the edge
    for i in range(17):
        x = 14 + i * 17 + rng.uniform(-6, 6)
        length = rng.uniform(10, 40)
        if world == "snow":
            poly(d, [(x - 6, 54), (x + 6, 54), (x + 0.5, 58 + length)], (205, 232, 255, 235))
            line(d, [(x + 2, 56), (x + 1, 52 + length)], (255, 255, 255, 230), 1.6)
        else:
            poly(d, [(x - 10, 52), (x + 10, 52), (x + rng.uniform(-4, 4), 56 + length)], rgba(mix(veg_d, veg_l, 0.18)))
            poly(d, [(x - 3, 52), (x + 8, 52), (x + 2, 52 + length * 0.7)], rgba(mix(veg_d, veg_l, 0.42)))
    # the thick mat
    d.rounded_rectangle(S(6, surface, w - 6, 64), 15 * SS, fill=rgba(mix(veg_d, veg_l, 0.25)))
    if world == "snow":
        for i in range(19):
            x = 16 + i * 15
            ellipse(d, x, 52 + rng.uniform(-2, 6), 13, 11, (160, 190, 230, 255))
            ellipse(d, x + 2, 45 + rng.uniform(-3, 2), 13, 11, (232, 242, 255, 255))
        for i in range(17):
            ellipse(d, 24 + i * 15.6, 41 + rng.uniform(-2, 2), 11, 8, (255, 255, 255, 255))
    else:
        clumps = [(rng.uniform(14, w - 14), rng.uniform(surface + 2, 63)) for _ in range(150)]
        for x, y in sorted(clumps, key=lambda c: -c[1]):
            lit = (63 - y) / 30 * 0.8 + x / w * 0.3 - 0.1
            lump(x, y, rng.uniform(5, 9), lit + rng.uniform(-0.12, 0.12))
            lump(x + 2, y - 2, rng.uniform(2, 3.5), lit + 0.3)
        for _ in range(70):  # blades
            x = rng.uniform(10, w - 10)
            tip = (x + rng.uniform(-3, 9), rng.uniform(17, 30))
            poly(d, [(x - 3, surface + 8), tip, (x + 3, surface + 8)], rgba(mix(veg_d, veg_l, rng.uniform(0.35, 1.0))))

    # small details, one kind set per world
    spots = sorted(rng.sample(range(24, w - 24, 26), 5))
    for i, x in enumerate(spots):
        x += rng.uniform(-6, 6)
        y = rng.uniform(27, 37)
        if world == "forest":
            col = rng.choice([(255, 255, 255), (255, 214, 74), (255, 143, 176)])
            line(d, [(x, 42), (x, y)], rgba(veg_d), 2)
            for k in range(5):
                a = k * 1.2566 + seed
                ellipse(d, x + math.cos(a) * 4.5, y + math.sin(a) * 3.8, 3.6, 3.2, rgba(col))
            ellipse(d, x, y, 2.6, 2.4, (230, 130, 20, 255))
        elif world == "sunset":
            col = rng.choice([(255, 190, 60), (240, 96, 48), (196, 52, 52)])
            dx = rng.choice([-1, 1])
            poly(d, [(x - 9 * dx, y + 8), (x - 2 * dx, y - 2), (x + 10 * dx, y + 2), (x + 2 * dx, y + 10)], rgba(col))
            line(d, [(x - 8 * dx, y + 8), (x + 8 * dx, y + 2)], (110, 30, 30, 255), 1.2)
        elif world == "night":
            col = (110, 240, 255) if i % 2 else (196, 140, 255)
            r = rng.uniform(6, 9)
            line(d, [(x, 44), (x, y)], (220, 230, 255, 255), 3.5)
            d.pieslice(S(x - r, y - r, x + r, y + r), 180, 360, fill=rgba(col))
            ellipse(d, x + r * 0.35, y - r * 0.5, 1.8, 1.5, (255, 255, 255, 255))
        elif i % 2 == 0:
            poly(d, [(x - 4, 40), (x, y - 4), (x + 4, 40)], (150, 214, 255, 255))
            poly(d, [(x, y - 4), (x + 4, 40), (x, 40)], (236, 250, 255, 255))
    img = down(img)
    if world == "night":  # soft light around the mushrooms
        halo = img.filter(ImageFilter.GaussianBlur(6))
        a = np.asarray(halo, np.float32).copy()
        a[..., 3] *= np.clip((np.asarray(halo)[..., 2] / 255 - 0.45) * 2, 0, 1) * 0.7
        a[36:, :, 3] = 0
        base = Image.fromarray(a.astype(np.uint8), "RGBA"); base.alpha_composite(img); img = base
    return img

# ---------------------------------------------------------------- pickups and effects

def coin():
    s = 64
    x, y = grid(s, s)
    u, v = (x - 32) / 30, (y - 32) / 30
    r = np.hypot(u, v)
    lit = np.clip(0.5 + (u * 0.55 - v * 0.65) * 0.7, 0, 1)[..., None]
    gold = np.array(rgb("b9720c")) * (1 - lit) + np.array(rgb("ffd83a")) * lit
    ridge = np.clip(1 - np.abs(r - 0.72) / 0.07, 0, 1)[..., None]
    gold = gold * (1 - ridge) + (np.array(rgb("fff3a8")) * lit + np.array(rgb("8a4d06")) * (1 - lit)) * ridge
    rim = np.clip((r - 0.86) / 0.06, 0, 1)[..., None]
    gold = gold * (1 - rim * 0.55) + np.array(rgb("7a4305")) * rim * 0.55
    img = from_array(gold, np.clip((1 - r) * 30, 0, 1))
    over, d = canvas(s, s)
    # a droplet stamped in the middle
    for dx, dy, col in ((-1.2, 1.2, (138, 77, 6, 255)), (0, 0, (255, 240, 150, 255))):
        poly(d, [(32 + dx, 17 + dy), (42 + dx, 35 + dy), (22 + dx, 35 + dy)], col)
        ellipse(d, 32 + dx, 37 + dy, 10.3, 9.5, col)
    ellipse(d, 36, 37, 2.6, 3.4, (255, 255, 255, 255))
    img.alpha_composite(down(over))
    return img

ORBS = {"FIRE": "ff8a1f", "RUBBER": "ff6fae", "ICE": "38cfee", "SHIELD": "9fb4ff", "MAGNET": "d353e8"}

def orb(power):
    """A glass marble with the power's symbol inside."""
    s = 80
    col = np.array(rgb(ORBS[power]), np.float32)
    x, y = grid(s, s)
    u, v = (x - 40) / 37, (y - 40) / 37
    r = np.hypot(u, v)
    shade = col * (0.62 + 0.3 * np.clip(u * 0.5 - v * 0.6 + 0.4, 0, 1))[..., None]
    pool = np.exp(-(((u + 0.2) / 0.5) ** 2 + ((v - 0.55) / 0.3) ** 2))[..., None]
    shade = shade + (255 - shade) * pool * 0.6
    rim = np.clip((r - 0.82) / 0.16, 0, 1)[..., None]
    shade = shade + (255 - shade) * rim * 0.55
    img = from_array(shade, np.clip((1 - r) * 36, 0, 1))
    over, d = canvas(s, s)
    white = (255, 255, 255, 255)
    if power == "FIRE":
        poly(d, [(42, 18), (52, 34), (55, 44), (50, 56), (40, 60), (29, 55), (26, 44), (31, 34), (35, 42), (38, 31)], white)
        ellipse(d, 40, 50, 6, 8, rgba((255, 150, 30)))
    elif power == "RUBBER":
        for off in (0, 16):
            line(d, [(27, 40 + off), (40, 27 + off), (53, 40 + off)], white, 7)
    elif power == "ICE":
        for k in range(6):
            a = k * math.pi / 3 + math.pi / 2
            c, sn = math.cos(a), math.sin(a)
            line(d, [(40, 40), (40 + c * 21, 40 + sn * 21)], white, 4.5)
            for side in (-0.6, 0.6):
                line(d, [(40 + c * 12, 40 + sn * 12), (40 + c * 12 + math.cos(a + side) * 8, 40 + sn * 12 + math.sin(a + side) * 8)], white, 3)
    elif power == "SHIELD":
        poly(d, [(40, 18), (59, 25), (57, 45), (40, 63), (23, 45), (21, 25)], white)
        poly(d, [(40, 26), (51, 30), (50, 43), (40, 54)], rgba(rgb(ORBS[power])))
    else:
        d.arc(S(22, 20, 58, 56), 0, 180, fill=white, width=11 * SS)
        for bx in (22, 47):
            d.rectangle(S(bx, 22, bx + 11, 38.5), fill=white)
            d.rectangle(S(bx, 22, bx + 11, 29), fill=(90, 30, 110, 255))
    glyph = down(over)
    shadow = flat((40, 10, 50), np.asarray(glyph.getchannel("A"), np.float32) / 255 * 0.45)
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(1.5)), (-2, 2))
    img.alpha_composite(glyph)
    gloss = np.exp(-((((u - 0.34) * 0.8 + (v + 0.56) * 0.6) / 0.28) ** 2 + (((v + 0.56) * 0.8 - (u - 0.34) * 0.6) / 0.14) ** 2) ** 2)
    img.alpha_composite(flat((255, 255, 255), gloss * 0.85))
    return img

def glow():
    x, y = grid(128, 128)
    r = np.clip(np.hypot(x - 64, y - 64) / 62, 0, 1)
    return flat((255, 255, 255), (1 - r) ** 2.2)

def sparkle():
    x, y = grid(64, 64)
    u, v = np.abs(x - 32) / 30, np.abs(y - 32) / 30
    star = np.clip(1 - (u ** 0.55 + v ** 0.55), 0, 1) * 2.4
    core = np.exp(-((u ** 2 + v ** 2) / 0.05))
    return flat((255, 255, 255), np.clip(star + core, 0, 1))

def haze():
    """Vertical fade, opaque at the bottom: pushes the scenery behind the platforms."""
    x, y = grid(16, 256)
    t = np.clip(y / 256, 0, 1)
    return flat((255, 255, 255), t * t * (3 - 2 * t))

def ray():
    x, y = grid(96, 512)
    across = np.exp(-(((x - 48) / 24) ** 2) ** 1.3)
    along = np.sin(np.clip(y / 512, 0, 1) * np.pi) ** 1.4
    return flat((255, 255, 255), across * along)

def leaf():
    """White, tinted in the game: leaves and petals on the wind."""
    img, d = canvas(48, 32)
    pts = [(4 + 40 * t, 16 - 12 * math.sin(math.pi * t) ** 0.8) for t in (i / 12 for i in range(13))]
    poly(d, pts + [(x, 32 - y) for x, y in pts[::-1]], (255, 255, 255, 255))
    poly(d, [(x, 32 - y) for x, y in pts] + [(44, 16), (4, 16)], (200, 200, 200, 255))
    line(d, [(2, 16), (36, 16)], (150, 150, 150, 255), 2)
    return down(img)

def flake():
    img, d = canvas(48, 48)
    for k in range(6):
        a = k * math.pi / 3
        c, s = math.cos(a), math.sin(a)
        line(d, [(24, 24), (24 + c * 20, 24 + s * 20)], (255, 255, 255, 255), 2.6)
        for side in (-0.7, 0.7):
            line(d, [(24 + c * 11, 24 + s * 11), (24 + c * 11 + math.cos(a + side) * 7, 24 + s * 11 + math.sin(a + side) * 7)], (255, 255, 255, 255), 2)
    ellipse(d, 24, 24, 4, 4, (255, 255, 255, 255))
    return down(img)

# ---------------------------------------------------------------- atlas

def bleed(img):
    """Give invisible pixels the colour of their neighbours, so mipmaps have no dark fringes."""
    a = np.asarray(img, np.float32)
    alpha = a[..., 3:] / 255
    out = a[..., :3].copy()
    missing = alpha[..., 0] == 0
    for radius in (2, 8, 32):
        def blur(v): return np.asarray(Image.fromarray(v.astype(np.uint8)).filter(ImageFilter.BoxBlur(radius)), np.float32)
        weight = blur(alpha[..., 0] * 255)
        color = blur(a[..., :3] * alpha)
        fill = missing & (weight > 0)
        out[fill] = np.clip(color[fill] / weight[fill][:, None] * 255, 0, 255)
        missing = missing & ~fill
    return Image.fromarray(np.dstack([out, a[..., 3]]).astype(np.uint8), "RGBA")

def regions():
    yield "jelly", jelly_body()
    yield "gloss", jelly_gloss()
    for f in (tuft, eye, pupil, eye_closed, eye_dizzy, mouth_smile, mouth_grit, mouth_open, cheek,
              coin, glow, sparkle, haze, ray, leaf, flake):
        yield f.__name__, f()
    for power in ORBS: yield f"orb_{power.lower()}", orb(power)
    for i, world in enumerate(LOOKS):
        yield f"pillar_{world}_narrow", pillar(world, 184, 10 + i)
        yield f"pillar_{world}_wide", pillar(world, 240, 20 + i)
        for n in range(2): yield f"cap_{world}_{n}", cap(world, n)

def pack(items, out, name, width, height):
    """Packs pictures on shelves, tallest first, and writes a libGDX atlas."""
    items = sorted(items, key=lambda r: (-r[1].height, -r[1].width, r[0]))
    page = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    mipmaps = name == "sprites"
    lines = [f"{os.path.basename(name)}.png", f"size:{width},{height}", "format:RGBA8888",
             "filter:MipMapLinearLinear,Linear" if mipmaps else "filter:Linear,Linear", "repeat:none"]
    x = y = PAD
    shelf = 0
    for region, img in items:
        if x + img.width + PAD > width:
            x, y, shelf = PAD, y + shelf + 2 * PAD, 0
        assert y + img.height + PAD <= height, f"atlas {name} is full"
        page.paste(img, (x, y))
        lines += [region, f"bounds:{x},{y},{img.width},{img.height}"]
        x += img.width + 2 * PAD
        shelf = max(shelf, img.height)
    bleed(page).save(out + name + ".png", optimize=True)
    with open(out + name + ".atlas", "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{name}: {len(items)} regions, used height {y + shelf}")

def build(out):
    pack(list(regions()), out, "sprites", ATLAS_W, ATLAS_H)

#!/usr/bin/env python3
"""Paints all the game art (original, generated). Run from the repo root:

    python3 tools/paint.py            # everything
    python3 tools/paint.py night      # the scenery of one world

Backgrounds and scenery are here (brushes in flora.py), the hero and platforms in sprites.py.
"""
import math, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import mascot
import sprites
from flora import (Canvas, SS, rgb, mix, clamp, ramp, ridge, ground, rock, clump, trunk, branch, broadleaf, pine,
                   fern, grass, flower, mushroom, vine, crystal, icicle, drift)

OUT = "app/src/main/assets/"

# Layer: pixel size, width in world units. All start 430 units below the platform surface.
FAR = (1024, 768, 1280)
MID = (2048, 1280, 1360)
NEAR = (2048, 896, 1360)
BOTTOM = -430

def noise(w, h, cell, seed):
    """Smooth noise in 0..1 that tiles horizontally."""
    r = np.random.default_rng(seed)
    gw, gh = max(2, w // cell), max(2, h // cell) + 1
    g = (r.random((gh, gw)) * 255).astype(np.uint8)
    g = np.concatenate([g, g, g], axis=1)
    big = Image.fromarray(g).resize((w * 3, h), Image.BICUBIC)
    return np.asarray(big.crop((w, 0, w * 2, h)), dtype=np.float32) / 255

def texture(img, amount, seed):
    """Brush-like colour variation over everything painted on a layer."""
    a = np.array(img)
    n = noise(img.width, img.height, 56, seed) * 0.6 + noise(img.width, img.height, 9, seed + 1) * 0.4
    k = (1 + (n - 0.5) * amount).astype(np.float32)
    for i in range(3):
        a[..., i] = np.clip(a[..., i] * k, 0, 255).astype(np.uint8)
    return Image.fromarray(a, "RGBA")

def wrap_blur(img, radius):
    pad = int(radius * 4) + 2
    t = Image.new("RGBA", (img.width + pad * 2, img.height))
    for x in (pad - img.width, pad, pad + img.width): t.paste(img, (x, 0))
    return t.filter(ImageFilter.GaussianBlur(radius)).crop((pad, 0, pad + img.width, img.height))

def mist(c, color, top, bottom, strength, seed=77):
    """Fog that thickens from `top` down to `bottom` (world units), tinting only what is painted."""
    y0, y1 = c.p(0, top)[1], c.p(0, bottom)[1]
    ramp_ = np.clip((np.arange(c.h, dtype=np.float32) - y0) / (y1 - y0), 0, 1)
    n = noise(c.w, c.h, 260, seed)
    k = (ramp_[:, None] * (0.55 + 0.45 * n) * strength).astype(np.float32)
    a = np.array(c.img)
    for i in range(3):
        a[..., i] = (a[..., i] * (1 - k) + color[i] * k).astype(np.uint8)
    c.img = Image.fromarray(a, "RGBA"); c.d = ImageDraw.Draw(c.img)

def finish(c, name, grain, blur, seed):
    img = texture(c.img, grain, seed).convert("RGBa").resize(c.out_size, Image.LANCZOS).convert("RGBA")
    if blur: img = wrap_blur(img, blur)
    sprites.bleed(img).save(OUT + name + ".png", optimize=True)

def spots(rng, width, count, jitter=0.42):
    """Uneven positions along a tileable width."""
    return [((i + 0.5 + rng.uniform(-jitter, jitter)) * width / count) % width for i in range(count)]

# ---------------------------------------------------------------- skies

# sky colours from the zenith to the horizon, sun or moon, its height, cloud shade, cloud light
SKIES = {
    "forest": (("2f79c4", "62acd8", "b9dfd2", "f6efc2"), "fff6c9", 0.31, "a9cfdc", "ffffff"),
    "sunset": (("34215f", "8a3f7e", "e9706a", "ffd07a"), "fff0b0", 0.47, "6b3474", "ffab7a"),
    "night":  (("02041a", "0b1644", "1d3574", "3f679c"), "f2f6ff", 0.31, "16255a", "6f8cc8"),
    "snow":   (("4d7fb8", "83b0d8", "c3ddee", "f4f6fb"), "ffffff", 0.31, "a9c4e0", "ffffff"),
}

def sky(name):
    stops, sun, sun_y, cloud_lo, cloud_hi = SKIES[name]
    w, h = 512, 1024
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip(y / (h * 0.7), 0, 1)
    at = [0, 0.38, 0.72, 1]
    a = np.dstack([np.interp(t, at, [rgb(s)[i] for s in stops]) for i in range(3)])
    sx, sy = w * 0.74, h * sun_y
    d = np.hypot(x - sx, y - sy)
    glow = (np.exp(-d / 120) * 0.7 + np.exp(-d / 420) * 0.22)[..., None]
    a = a * (1 - glow) + np.array(rgb(sun)) * glow

    def paint(mask, color):
        nonlocal a
        a = a * (1 - mask[..., None]) + np.array(color) * mask[..., None]

    if name == "night":  # a river of faint light across the sky
        band = np.exp(-(((y - 140 - x * 0.55) / 90.0) ** 2))
        paint(band * np.clip(noise(w, h, 70, 5) * 1.6 - 0.55, 0, 1) * 0.55, rgb("8fa4ee"))
        paint(band * np.clip(noise(w, h, 24, 6) * 1.8 - 0.9, 0, 1) * 0.4, rgb("d7b4ff"))
    if name == "snow":   # quiet aurora
        for k, (col, level) in enumerate((("8ff0d8", 190), ("b7c8ff", 300))):
            wave = level + np.sin(x / w * 6.28 * (k + 1) + k * 2) * 45 + (noise(w, h, 90, 8 + k) - 0.5) * 70
            rays = 0.55 + 0.9 * noise(w, 2, 14, 20 + k)[0][None, :]
            up = np.where(y < wave, np.exp(-(wave - y) / 110), np.exp(-(y - wave) / 14))
            paint(np.clip(up * rays * 0.34, 0, 0.5), rgb(col))

    # clouds: stretched noise, lit from above and from the sun
    big = Image.fromarray((noise(w // 2, h, 62, 31 + len(name)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    field = np.asarray(big, np.float32) / 255 * 0.72 + noise(w, h, 22, 41) * 0.28
    place = np.exp(-(((y - h * (0.46 if name == "sunset" else 0.4)) / (h * 0.13)) ** 2))
    cover = np.clip((field - 0.52) * 3.4, 0, 1) * place * (0.6 if name == "night" else 0.85)
    lit = np.clip((field - np.roll(field, 16, axis=0)) * 5 + 0.45, 0, 1)
    color = np.array(rgb(cloud_lo)) * (1 - lit[..., None]) + np.array(rgb(cloud_hi)) * lit[..., None]
    a = a * (1 - cover[..., None]) + color * cover[..., None]

    # the sun or moon itself
    disc = np.clip(31 - d, 0, 1)
    body = np.ones(a.shape) * np.array(rgb(sun))
    if name == "night":
        body = body * (0.86 + 0.2 * np.clip(noise(w, h, 9, 3) * 1.4 - 0.2, 0, 1))[..., None]
        for cx, cy, r in ((-9, -6, 7), (8, 4, 9), (-3, 13, 5), (12, -11, 4)):
            crater = np.clip(r - np.hypot(x - sx - cx, y - sy - cy), 0, 2) / 2
            body -= crater[..., None] * 24
    a = a * (1 - disc[..., None]) + body * disc[..., None]
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")

    over = Image.new("RGBA", (w * 2, h * 2)); od = ImageDraw.Draw(over); rng = random.Random(name)
    if name == "night":
        for _ in range(900):
            px, py = rng.random() * w * 2, rng.random() ** 1.3 * h * 1.25
            r = rng.choice([0.9, 0.9, 1.2, 1.5, 2.2])
            tint = rng.choice([(255, 255, 255), (190, 214, 255), (255, 232, 196)])
            od.ellipse([px - r, py - r, px + r, py + r], fill=tint + (rng.randint(70, 235),))
        for _ in range(16):
            px, py, r = rng.random() * w * 2, rng.random() * h * 0.8, rng.uniform(7, 13)
            od.line([px - r, py, px + r, py], fill=(230, 240, 255, 130), width=2)
            od.line([px, py - r, px, py + r], fill=(230, 240, 255, 130), width=2)
            od.ellipse([px - 2.5, py - 2.5, px + 2.5, py + 2.5], fill=(255, 255, 255, 255))
    img.alpha_composite(over.resize((w, h), Image.LANCZOS))
    # fine grain keeps the gradient free of bands
    out = np.array(img.convert("RGB"), np.float32) + np.random.default_rng(1).uniform(-1.6, 1.6, (h, w, 1))
    Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGB").save(OUT + f"{name}_sky.png", optimize=True)

# ---------------------------------------------------------------- forest

F_WOOD = (rgb("33222a"), rgb("9a7350"))
F_LEAF = ramp(rgb("0f3634"), rgb("34813f"), rgb("c6e65a"))
F_LEAF2 = ramp(rgb("123f45"), rgb("2c7a60"), rgb("9fdc86"))
F_MOSS = ramp(rgb("1d4a2c"), rgb("4f8f34"), rgb("c4e04c"))
F_STONE = (rgb("2c3440"), rgb("a8a794"))
F_AIR = rgb("c4e6d2")

def forest_far():
    c = Canvas(FAR[0], FAR[1], FAR[2], BOTTOM); rng = random.Random("forest far")
    ground(c, ridge(c, rng, 250, 75, sharp=True), rgb("8fbfc4"), F_AIR, 260); a = c.take()
    pale = ramp(rgb("4d8a86"), rgb("69a592"), rgb("a6d0a0"))
    base = ridge(c, rng, 90, 34)
    for x in spots(rng, c.units_w, 5):  # ancient trees towering over the rest
        h = rng.uniform(170, 270)
        trunk(c, rng, x, base(x) - 20, h, rng.uniform(22, 32), rgb("547f80"), rgb("8fb4a0"))
        for dx, dy, r in ((-60, -30, 55), (55, -10, 60), (0, 35, 75)):
            clump(c, rng, x + dx * 0.7, base(x) + h + dy * 0.7, r * 0.85, r * 0.55, pale, 11, "dab", 1.0)
    giants = c.take()
    for x in spots(rng, c.units_w, 34):
        clump(c, rng, x, base(x) + rng.uniform(-10, 40), rng.uniform(30, 62), rng.uniform(26, 58), pale, 12, "dab", 0.8)
    ground(c, base, rgb("5d9a89"), F_AIR, 230)
    c.depth([(a, F_AIR, 0.15), (giants, F_AIR, 0.34), (c.take(), F_AIR, 0.12)])
    mist(c, F_AIR, 190, -110, 0.92)
    finish(c, "forest_far", 0.14, 1.4, 3)

def forest_mid():
    c = Canvas(MID[0], MID[1], MID[2], BOTTOM); rng = random.Random("forest mid")
    y = ridge(c, rng, 10, 24)
    for x in spots(rng, c.units_w, 15):  # back row
        if rng.random() < 0.3: pine(c, rng, x, y(x), rng.uniform(220, 330), F_WOOD[0], F_LEAF2)
        else: broadleaf(c, rng, x, y(x), rng.uniform(190, 330), *F_WOOD, F_LEAF2, 12)
    ground(c, ridge(c, rng, -5, 18), F_LEAF2[4], F_LEAF2[2])
    back = c.take()
    y = ridge(c, rng, -40, 22)
    trees = spots(rng, c.units_w, 5, 0.3)
    for i, x in enumerate(trees):  # great old trees
        h = rng.uniform(380, 470)
        trunk(c, rng, x, y(x), h * 0.72, rng.uniform(38, 58), *F_WOOD, rng.uniform(-0.07, 0.07))
        for side in (-1, 1):
            tip = (x + side * rng.uniform(70, 130), y(x) + h * rng.uniform(0.6, 0.72))
            branch(c, x, y(x) + h * 0.45, *tip, mix(*F_WOOD, 0.3), 16)
            clump(c, rng, tip[0], tip[1] + 14, rng.uniform(58, 82), rng.uniform(36, 52), F_LEAF, 15)
        for dx, dy, r in ((-52, -34, 66), (58, -26, 70), (0, 22, 92)):
            clump(c, rng, x + dx, y(x) + h * 0.8 + dy, r, r * 0.64, F_LEAF, 16)
        for _ in range(rng.randint(2, 4)):
            vine(c, rng, x + rng.uniform(-110, 110), y(x) + h * rng.uniform(0.62, 0.76), rng.uniform(60, 180), F_LEAF, 13)
    for x in spots(rng, c.units_w, 6):  # young trees in the gaps
        broadleaf(c, rng, x, y(x), rng.uniform(130, 210), *F_WOOD, F_LEAF, 12)
    ground(c, y, F_MOSS[3], F_LEAF[1])
    middle = c.take()
    y = ridge(c, rng, -82, 20)
    ground(c, y, F_MOSS[2], F_LEAF[0])
    for x in spots(rng, c.units_w, 26):
        kind = rng.random()
        if kind < 0.45: clump(c, rng, x, y(x) + 6, rng.uniform(24, 52), rng.uniform(16, 30), rng.choice([F_LEAF, F_LEAF2]), 11)
        elif kind < 0.7: fern(c, rng, x, y(x) - 4, rng.uniform(34, 62), F_MOSS)
        elif kind < 0.85: rock(c, rng, x, y(x) - 14, rng.uniform(40, 90), rng.uniform(26, 50), *F_STONE, F_MOSS)
        else:
            cap = rng.choice([rgb("e8604c"), rgb("f2a83c"), rgb("e8e0c8")])
            for k in range(3): mushroom(c, rng, x + k * 17 - 17, y(x) - 6, rng.uniform(20, 44), cap, lean=rng.uniform(-0.2, 0.2))
    for x in spots(rng, c.units_w, 60):
        grass(c, rng, x, y(x), rng.uniform(14, 30), F_MOSS, 9, 12)
    front = c.take()
    c.depth([(back, F_AIR, 0.5), (middle, F_AIR, 0.22), (front, F_AIR, 0.1)])
    mist(c, F_AIR, -20, -330, 0.82)
    finish(c, "forest_mid", 0.24, 0.5, 7)

def forest_near():
    c = Canvas(NEAR[0], NEAR[1], NEAR[2], BOTTOM); rng = random.Random("forest near")
    greens = ramp(rgb("071f22"), rgb("1c5434"), rgb("8ec044"))
    y = ridge(c, rng, -105, 26)
    for x in spots(rng, c.units_w, 30):
        kind = rng.random()
        if kind < 0.42: fern(c, rng, x, y(x) - 6, rng.uniform(55, 105), greens, 10)
        elif kind < 0.72: clump(c, rng, x, y(x), rng.uniform(34, 66), rng.uniform(24, 46), greens, 16)
        elif kind < 0.86:
            for k in range(rng.randint(2, 4)):
                flower(c, rng, x + rng.uniform(-30, 30), y(x) - 10, rng.uniform(34, 78),
                       rng.choice([rgb("ffe066"), rgb("ff8fb8"), rgb("f4f1ff"), rgb("b58cff")]), (255, 170, 40), greens[5], rng.uniform(8, 12))
        else:
            rock(c, rng, x, y(x) - 18, rng.uniform(60, 120), rng.uniform(34, 62), rgb("18242c"), rgb("77806c"), F_MOSS[:7])
            mushroom(c, rng, x + rng.uniform(-40, 40), y(x) - 4, rng.uniform(34, 70), rgb("d8473c"))
    ground(c, y, greens[4], greens[0])
    for x in spots(rng, c.units_w, 90):
        grass(c, rng, x, y(x) - 4, rng.uniform(16, 42), greens, 12, 15)
    a = c.take()
    for level, size in ((-190, 60), (-290, 70)):  # deeper undergrowth fills the bottom of tall screens
        y = ridge(c, rng, level, 24)
        for x in spots(rng, c.units_w, 24):
            if rng.random() < 0.5: fern(c, rng, x, y(x), rng.uniform(size, size * 1.7), greens[:7])
            else: clump(c, rng, x, y(x), rng.uniform(40, 80), rng.uniform(30, 50), greens[:7], 18)
        for x in spots(rng, c.units_w, 3):
            c.line([(x - 120, y(x) - 30), (x - 30, y(x) + 34), (x + 50, y(x) + 8), (x + 130, y(x) - 40)], rgb("241a1e"), 17)
            c.line([(x - 116, y(x) - 25), (x - 30, y(x) + 39), (x + 50, y(x) + 13)], rgb("5c4432"), 5)
        ground(c, y, greens[2], greens[0], 120)
    b = c.take()
    c.depth([(a, F_AIR, 0.0), (b, rgb("06171c"), 0.3)])
    finish(c, "forest_near", 0.26, 0.6, 11)

# ---------------------------------------------------------------- sunset

S_LEAF = ramp(rgb("3a0f38"), rgb("a8343c"), rgb("ffbe4e"))
S_GOLD = ramp(rgb("5a1c3a"), rgb("d46a30"), rgb("ffe27a"))
S_DUSK = ramp(rgb("2c0e34"), rgb("5e1f46"), rgb("d9693e"))
S_WOOD = (rgb("24081f"), rgb("8c3a3a"))
S_AIR = rgb("f7a184")

def mesa(c, rng, x, base, w, h, dark, light):
    """A layered rock tower."""
    levels = 16
    left, right = [], []
    for i in range(levels + 1):
        t = i / levels
        k = 1 - 0.42 * t + rng.uniform(-0.16, 0.14) - (0.12 if i % 5 == 3 else 0)
        left.append((x - w / 2 * k, base + h * t)); right.append((x + w / 2 * k, base + h * t + rng.uniform(-5, 5)))
    c.polygon(left + right[::-1], mix(dark, light, 0.25))
    for i in range(levels):
        (lx, ly), (ux, uy) = left[i], left[i + 1]
        (rx, ry), (vx, vy) = right[i], right[i + 1]
        cut_lo, cut_hi = lx + (rx - lx) * rng.uniform(0.5, 0.68), ux + (vx - ux) * rng.uniform(0.5, 0.68)
        c.polygon([(cut_lo, ly), (rx, ry), (vx, vy), (cut_hi, uy)], mix(dark, light, rng.uniform(0.62, 0.95)))
        c.line([(ux, uy), (vx, vy)], mix(dark, light, 1.0), 2.5)
        c.line([(lx, ly + 6), (rx, ry + 6)], dark, 1.5)
    for _ in range(int(w * h / 900)):
        t, u = rng.random() * 0.95, rng.uniform(-0.4, 0.4)
        px, py = x + u * w * (1 - 0.42 * t), base + h * t
        c.line([(px, py), (px + rng.uniform(-4, 4), py + rng.uniform(8, 30))], mix(dark, light, 0.9 if u > 0.1 else 0.05), rng.uniform(1.5, 4))
    for i in range(int(w / 9)):
        u = rng.uniform(-0.3, 0.3)
        c.stamp("dab", mix(light, (255, 214, 130), 0.4), x + u * w, base + h + rng.uniform(-6, 5), rng.uniform(10, 18), rng.uniform(-20, 20))

def acacia(c, rng, x, base, height, shades, wood):
    """Flat layered crowns on a forked trunk."""
    lean = rng.uniform(-0.18, 0.18)
    fork = (x + lean * height * 0.5, base + height * 0.45)
    trunk(c, rng, x, base, height * 0.46, height * 0.09, *wood, lean, True)
    pads = [(rng.uniform(-0.48, -0.25), rng.uniform(0.68, 0.8), 0.27), (rng.uniform(0.22, 0.48), rng.uniform(0.74, 0.86), 0.3),
            (rng.uniform(-0.12, 0.12), rng.uniform(0.92, 1.0), 0.34)]
    for dx, dy, r in pads:
        tip = (x + dx * height, base + dy * height)
        branch(c, fork[0], fork[1], tip[0], tip[1], mix(*wood, 0.3), height * 0.04, 0.12)
    for dx, dy, r in pads:
        for k in range(3):
            clump(c, rng, x + (dx + rng.uniform(-0.12, 0.12)) * height, base + (dy + 0.035 * k - 0.02) * height,
                  r * height * (1 - 0.18 * k), r * height * 0.22, shades, 11)

def plume(c, rng, x, base, height, stem, head):
    for _ in range(rng.randint(4, 7)):
        bend = rng.uniform(-0.4, 0.4) * height
        h = height * rng.uniform(0.6, 1.0)
        tip = (x + bend, base + h)
        c.line([(x, base - 5), (x + bend * 0.3, base + h * 0.6), tip], stem, 2)
        for i in range(34):
            t = i / 34
            px, py = tip[0] + bend * 0.14 * t, tip[1] - h * 0.02 + h * 0.24 * t - 8
            side = rng.choice([-1, 1])
            c.stamp("needle", head[int(clamp(0.4 + side * 0.3 + rng.uniform(-0.15, 0.3)) * (len(head) - 1))],
                    px + side * 5 * (1 - t), py, 17 * (1 - t * 0.6), 90 - side * 34)

def arch(c, rng, x, base, w, h, dark, light):
    """A broken stone arch, older than the trees."""
    def block(px, py, bw, bh, angle):
        ca, sa = math.cos(angle), math.sin(angle)
        def at(dx, dy): return (px + dx * ca - dy * sa, py + dx * sa + dy * ca)
        c.polygon([at(-bw / 2, -bh / 2), at(bw / 2, -bh / 2), at(bw / 2, bh / 2), at(-bw / 2, bh / 2)], mix(dark, light, rng.uniform(0.2, 0.5)))
        c.polygon([at(bw * 0.18, -bh / 2), at(bw / 2, -bh / 2), at(bw / 2, bh / 2), at(bw * 0.18, bh / 2)], mix(dark, light, 0.75))
        c.line([at(-bw / 2, bh / 2), at(bw / 2, bh / 2)], mix(dark, light, 1.0), 2)
        for _ in range(9):
            c.stamp("dab", mix(dark, light, rng.uniform(0.3, 0.6)), *at(rng.uniform(-0.35, 0.35) * bw, rng.uniform(-0.3, 0.3) * bh), rng.uniform(4, 8), rng.uniform(0, 180))
    post = w * 0.2
    for side in (-1, 1):
        for i in range(int(h * 0.62 / 24)):
            block(x + side * w / 2 + rng.uniform(-3, 3), base + 12 + i * 24, post * rng.uniform(0.9, 1.1), 23, rng.uniform(-0.04, 0.04))
    n = 13
    for i in range(n):
        a = math.pi * (i + 0.5) / n
        if 0.56 * n < i < 0.72 * n: continue  # the fallen stones
        block(x - math.cos(a) * w / 2, base + h * 0.62 + math.sin(a) * w * 0.42, math.pi * w / 2 / n * 1.02, post * 0.75, math.pi / 2 - a)

def sunset_far():
    c = Canvas(FAR[0], FAR[1], FAR[2], BOTTOM); rng = random.Random("sunset far")
    ground(c, ridge(c, rng, 190, 55, sharp=True), rgb("b0628e"), S_AIR, 250)
    a = c.take()
    y = ridge(c, rng, 40, 30)
    for x in spots(rng, c.units_w, 7):
        mesa(c, rng, x, y(x) - 30, rng.uniform(70, 170), rng.uniform(120, 340), rgb("5b2b66"), rgb("e08a76"))
    ground(c, y, rgb("8a3f6c"), S_AIR, 220)
    for x in spots(rng, c.units_w, 40):
        clump(c, rng, x, y(x) + 6, rng.uniform(12, 30), rng.uniform(9, 20), ramp(rgb("63285a"), rgb("93456a"), rgb("e8916a")), 8, "dab")
    c.depth([(a, S_AIR, 0.3), (c.take(), S_AIR, 0.16)])
    mist(c, S_AIR, 170, -110, 0.88)
    finish(c, "sunset_far", 0.14, 1.3, 13)

def sunset_mid():
    c = Canvas(MID[0], MID[1], MID[2], BOTTOM); rng = random.Random("sunset mid")
    y = ridge(c, rng, 15, 30)
    for x in spots(rng, c.units_w, 9):
        acacia(c, rng, x, y(x), rng.uniform(120, 230), S_LEAF, S_WOOD)
    ground(c, y, S_GOLD[3], S_LEAF[1])
    back = c.take()
    y = ridge(c, rng, -45, 24)
    for x in spots(rng, c.units_w, 5, 0.35):
        acacia(c, rng, x, y(x), rng.uniform(250, 400), rng.choice([S_LEAF, S_GOLD]), S_WOOD)
    for x in spots(rng, c.units_w, 2, 0.2):
        w, h = rng.uniform(130, 170), rng.uniform(190, 230)
        arch(c, rng, x, y(x) - 10, w, h, rgb("34102f"), rgb("c97058"))
        for k in range(4):
            vine(c, rng, x + rng.uniform(-w / 2, w / 2), y(x) + h * rng.uniform(0.7, 0.92), rng.uniform(40, 100), S_LEAF, 10)
    ground(c, y, S_GOLD[2], S_LEAF[0])
    for x in spots(rng, c.units_w, 80):
        grass(c, rng, x, y(x), rng.uniform(22, 54), S_GOLD, 12, 14)
    for x in spots(rng, c.units_w, 9):
        rock(c, rng, x, y(x) - 16, rng.uniform(46, 100), rng.uniform(28, 62), rgb("36102f"), rgb("c4654a"))
    middle = c.take()
    y = ridge(c, rng, -100, 22)
    ground(c, y, S_LEAF[3], S_DUSK[0])
    for x in spots(rng, c.units_w, 22):
        if rng.random() < 0.55: clump(c, rng, x, y(x) + 4, rng.uniform(28, 60), rng.uniform(18, 34), rng.choice([S_LEAF, S_GOLD]), 12)
        else: plume(c, rng, x, y(x), rng.uniform(60, 120), S_DUSK[4], S_GOLD[3:])
    front = c.take()
    c.depth([(back, S_AIR, 0.46), (middle, S_AIR, 0.18), (front, S_AIR, 0.1)])
    mist(c, S_AIR, -30, -340, 0.75)
    finish(c, "sunset_mid", 0.22, 0.5, 17)

def sunset_near():
    c = Canvas(NEAR[0], NEAR[1], NEAR[2], BOTTOM); rng = random.Random("sunset near")
    a_list = []
    for level, size, count in ((-112, 1.0, 34), (-200, 1.2, 24), (-300, 1.35, 22)):
        y = ridge(c, rng, level, 28)
        for x in spots(rng, c.units_w, count):
            kind = rng.random()
            if kind < 0.3: plume(c, rng, x, y(x) - 8, rng.uniform(75, 140) * size, S_DUSK[3], S_DUSK[3:])
            elif kind < 0.55: fern(c, rng, x, y(x) - 6, rng.uniform(46, 84) * size, S_DUSK)
            elif kind < 0.8: clump(c, rng, x, y(x), rng.uniform(32, 66) * size, rng.uniform(22, 40) * size, S_DUSK, 15)
            elif kind < 0.9:
                for k in range(3):
                    flower(c, rng, x + rng.uniform(-28, 28), y(x) - 8, rng.uniform(30, 66), rng.choice([rgb("ff8a3c"), rgb("ffc24a"), rgb("e0486a")]),
                           (120, 30, 40), S_DUSK[5], rng.uniform(8, 11))
            else: rock(c, rng, x, y(x) - 18, rng.uniform(60, 130), rng.uniform(34, 70), rgb("1d0720"), rgb("8a3a45"))
        ground(c, y, S_DUSK[3], S_DUSK[0], 130)
        for x in spots(rng, c.units_w, 70):
            grass(c, rng, x, y(x) - 4, rng.uniform(16, 44), S_DUSK, 11, 15)
        a_list.append(c.take())
    c.depth([(a_list[0], S_AIR, 0.0), (a_list[1], rgb("170418"), 0.22), (a_list[2], rgb("170418"), 0.42)])
    finish(c, "sunset_near", 0.24, 0.6, 19)

# ---------------------------------------------------------------- night

N_LEAF = ramp(rgb("050d26"), rgb("143a5c"), rgb("5fa8b0"))
N_DEEP = ramp(rgb("03081a"), rgb("0b2440"), rgb("2f6e82"))
N_WOOD = (rgb("070a1c"), rgb("3e5484"))
N_AIR = rgb("33589a")
GLOWS = [rgb("5ff0ff"), rgb("b48cff"), rgb("7affc0"), rgb("ff8ad8")]

def peaks(c, rng, base, count, height, dark, light, snow=None):
    """Mountains with a shaded and a lit face."""
    for x in spots(rng, c.units_w, count, 0.3):
        h, w = rng.uniform(0.55, 1.0) * height, rng.uniform(260, 420)
        def side(sign):
            pts = []
            shoulder = rng.uniform(0.3, 0.6)
            for i in range(1, 18):
                t = i / 18
                bump = 0.14 * h * max(0, 1 - abs(t - shoulder) / 0.16)
                pts.append((x + sign * w / 2 * t + rng.uniform(-7, 7), base + h * (1 - t ** 0.82) + bump + rng.uniform(-13, 9)))
            return pts + [(x + sign * w / 2, base - 40)]
        left, right = side(-1), side(1)
        spine = [(x, base + h), (x + rng.uniform(-20, 20), base + h * 0.66), (x + rng.uniform(-35, 25), base + h * 0.34), (x + rng.uniform(-20, 40), base - 40)]
        c.polygon([spine[0]] + left + spine[::-1][:-1], dark)
        c.polygon([spine[0]] + right + spine[::-1][:-1], light)
        if snow:
            cap = lambda pts: [p for p in pts if p[1] > base + h * 0.6]
            for face, shade in ((left, snow[0]), (right, snow[1])):
                edge = cap(face)
                if not edge: continue
                low = [(edge[-1][0] * (1 - t) + spine[1][0] * t,
                        edge[-1][1] * (1 - t) + spine[1][1] * t + (rng.uniform(6, 28) if i % 2 else -rng.uniform(8, 36)))
                       for i, t in enumerate(j / 8 for j in range(1, 8))]
                c.polygon([spine[0]] + edge + low + [spine[1]], shade)
        for _ in range(46):  # gullies and ribs break up the faces
            u, v = rng.uniform(-0.8, 0.8), rng.uniform(0.05, 0.8)
            px, py = x + u * w / 2 * (1 - v), base + h * v * 0.95
            length = rng.uniform(20, 70)
            base_col = dark if u < 0 else light
            col = mix(base_col, (255, 255, 255) if rng.random() < 0.45 else (10, 14, 40), 0.2)
            if snow and v > 0.55: col = snow[0] if u < 0.2 else snow[1]
            c.polygon([(px, py), (px + u * length * 0.5 + 5, py - length * 0.6), (px + u * length, py - length)], col, 190)

def willow(c, rng, x, base, height, shades, wood, strands=26):
    trunk(c, rng, x, base, height * 0.66, height * 0.11, *wood, rng.uniform(-0.2, 0.2))
    for side in (-1, 1, -1, 1):
        tip = (x + side * height * rng.uniform(0.18, 0.46), base + height * rng.uniform(0.7, 0.92))
        branch(c, x, base + height * rng.uniform(0.42, 0.6), *tip, mix(*wood, 0.35), height * 0.04)
    for _ in range(7):
        clump(c, rng, x + rng.uniform(-0.34, 0.34) * height, base + height * rng.uniform(0.74, 0.92), height * 0.2, height * 0.1, shades, 11)
    for _ in range(strands):
        px = x + rng.uniform(-0.48, 0.48) * height
        vine(c, rng, px, base + height * (0.9 - abs(px - x) / height * 0.3), height * rng.uniform(0.18, 0.46), shades, 9)

def bells(c, rng, x, base, height, color, stem):
    """Curved stems holding drops of light."""
    for _ in range(rng.randint(2, 4)):
        side = rng.choice([-1, 1])
        h = height * rng.uniform(0.55, 1.0)
        tip = (x + side * h * 0.42, base + h * 0.82)
        c.line([(x, base - 5), (x + side * h * 0.08, base + h * 0.7), (x + side * h * 0.25, base + h), tip], stem, 2.4)
        c.glow(tip[0], tip[1] - 7, h * 0.34, color, 0.55)
        c.ellipse(tip[0], tip[1] - 8, 5.5, 7.5, color)
        c.ellipse(tip[0] + 1.6, tip[1] - 6, 2.4, 3.4, (245, 255, 255))
    for k in range(5):
        c.stamp("leaf", stem, x + (k - 2) * 8, base + 8 + abs(k - 2) * -1, 24, 90 - (k - 2) * 34)

def night_far():
    c = Canvas(FAR[0], FAR[1], FAR[2], BOTTOM); rng = random.Random("night far")
    peaks(c, rng, 40, 5, 380, rgb("1c2f66"), rgb("5474ae"), (rgb("5c76ac"), rgb("b8cdf2")))
    a = c.take()
    y = ridge(c, rng, 75, 36)
    for x in spots(rng, c.units_w, 62):
        pine(c, rng, x, y(x) - 12, rng.uniform(55, 125), rgb("0e1c48"), ramp(rgb("122658"), rgb("23427c"), rgb("5a80b4")))
    ground(c, y, rgb("1f3b72"), N_AIR, 220)
    c.depth([(a, N_AIR, 0.2), (c.take(), N_AIR, 0.14)])
    mist(c, N_AIR, 160, -120, 0.85)
    finish(c, "night_far", 0.12, 1.2, 23)

def night_mid():
    c = Canvas(MID[0], MID[1], MID[2], BOTTOM); rng = random.Random("night mid")
    y = ridge(c, rng, 10, 26)
    for x in spots(rng, c.units_w, 18):
        pine(c, rng, x, y(x), rng.uniform(170, 340), N_WOOD[0], N_LEAF)
    ground(c, y, N_LEAF[4], N_LEAF[1])
    back = c.take()
    y = ridge(c, rng, -45, 24)
    for x in spots(rng, c.units_w, 4, 0.32):
        willow(c, rng, x, y(x), rng.uniform(290, 420), N_LEAF, N_WOOD)
    for x in spots(rng, c.units_w, 6):
        pine(c, rng, x, y(x), rng.uniform(120, 230), N_WOOD[0], N_LEAF)
    ground(c, y, N_LEAF[3], N_DEEP[1])
    for x in spots(rng, c.units_w, 16):
        col = rng.choice(GLOWS[:3])
        if rng.random() < 0.5:
            for k in range(rng.randint(2, 4)):
                mushroom(c, rng, x + k * 16, y(x) - 8, rng.uniform(16, 40), mix(col, (30, 40, 110), 0.2), (170, 200, 235), rng.uniform(-0.2, 0.2), col, (240, 255, 255))
        else: bells(c, rng, x, y(x) - 6, rng.uniform(36, 70), col, N_LEAF[5])
    middle = c.take()
    y = ridge(c, rng, -100, 20)
    ground(c, y, N_DEEP[4], N_DEEP[0])
    for x in spots(rng, c.units_w, 28):
        kind = rng.random()
        if kind < 0.45: fern(c, rng, x, y(x) - 4, rng.uniform(34, 66), N_LEAF)
        elif kind < 0.8: clump(c, rng, x, y(x) + 4, rng.uniform(26, 54), rng.uniform(16, 32), N_LEAF, 12)
        else: rock(c, rng, x, y(x) - 14, rng.uniform(44, 96), rng.uniform(28, 58), rgb("0a1030"), rgb("66799f"), N_DEEP[3:])
    for _ in range(120):
        x = rng.random() * c.units_w
        px, py, col = x, y(x) + rng.uniform(-70, 24), rng.choice(GLOWS)
        c.glow(px, py, 9, col, 0.7); c.ellipse(px, py, 1.6, 1.6, (240, 255, 255))
    front = c.take()
    c.depth([(back, N_AIR, 0.45), (middle, N_AIR, 0.16), (front, N_AIR, 0.04)])
    mist(c, N_AIR, -40, -340, 0.62)
    finish(c, "night_mid", 0.2, 0.5, 29)

def night_near():
    c = Canvas(NEAR[0], NEAR[1], NEAR[2], BOTTOM); rng = random.Random("night near")
    sheets = []
    for level, size, count in ((-112, 1.0, 30), (-205, 1.2, 24), (-305, 1.3, 22)):
        y = ridge(c, rng, level, 28)
        for x in spots(rng, c.units_w, count):
            kind = rng.random()
            col = rng.choice(GLOWS)
            if kind < 0.34: fern(c, rng, x, y(x) - 6, rng.uniform(50, 95) * size, N_DEEP, 10)
            elif kind < 0.62: clump(c, rng, x, y(x), rng.uniform(32, 64) * size, rng.uniform(22, 42) * size, N_DEEP, 15)
            elif kind < 0.76: bells(c, rng, x, y(x) - 6, rng.uniform(46, 90), col, N_DEEP[6])
            elif kind < 0.9:
                for k in range(rng.randint(1, 3)):
                    mushroom(c, rng, x + k * 24, y(x) - 8, rng.uniform(24, 62), mix(col, (20, 24, 80), 0.3), (150, 176, 220), rng.uniform(-0.2, 0.2), col, (232, 255, 255))
            else: rock(c, rng, x, y(x) - 18, rng.uniform(60, 130), rng.uniform(34, 70), rgb("040818"), rgb("46588a"), N_DEEP[2:7])
        ground(c, y, N_DEEP[3], N_DEEP[0], 130)
        for x in spots(rng, c.units_w, 70):
            grass(c, rng, x, y(x) - 4, rng.uniform(14, 40), N_DEEP, 11, 15)
        sheets.append(c.take())
    c.depth([(sheets[0], N_AIR, 0.0), (sheets[1], rgb("01040f"), 0.18), (sheets[2], rgb("01040f"), 0.36)])
    finish(c, "night_near", 0.22, 0.6, 31)

# ---------------------------------------------------------------- snow

W_PINE = ramp(rgb("14304e"), rgb("33647e"), rgb("a9d4dc"))
W_SNOW = (rgb("9dbbe0"), rgb("d8e8f8"), rgb("ffffff"))
W_DRIFT = (rgb("7f9fca"), rgb("b4cdea"), rgb("f2f8ff"))
W_AIR = rgb("e2eefa")

def frozen_fall(c, rng, x, top, bottom, width):
    """A waterfall caught by the frost, between two cliffs."""
    for side in (-1, 1):
        for i in range(6):
            rock(c, rng, x + side * (width * 0.8 + rng.uniform(0, 26)), bottom + i * (top - bottom) / 7, width * 1.1,
                 (top - bottom) / 4.2, rgb("34507a"), rgb("a8c0e0"), [W_SNOW[0], W_SNOW[1], W_SNOW[2]])
    c.polygon([(x - width * 0.42, top), (x + width * 0.42, top), (x + width * 0.55, bottom), (x - width * 0.55, bottom)], (150, 200, 238))
    for _ in range(70):
        px, py = x + rng.uniform(-0.45, 0.45) * width, rng.uniform(bottom, top)
        c.line([(px, py), (px + rng.uniform(-3, 3), max(bottom, py - rng.uniform(20, 90)))],
               rng.choice([(226, 246, 255), (190, 226, 250), (112, 168, 222)]), rng.uniform(1.5, 4.5))
    for i in range(16):
        icicle(c, rng, x - width * 0.52 + i * width / 15, top + rng.uniform(-6, 4), rng.uniform(16, 52), rng.uniform(5, 10))

def frost_bush(c, rng, x, base, size):
    for i in range(9):
        a = math.radians(25 + i * 16 + rng.uniform(-8, 8))
        tip = (x + math.cos(a) * size * rng.uniform(0.6, 1), base + math.sin(a) * size * rng.uniform(0.6, 1))
        pts = branch(c, x, base - 4, tip[0], tip[1], (70, 90, 128), size * 0.055, 0.1)
        for px, py in pts[3:]:
            twig = (px + rng.uniform(-14, 14), py + rng.uniform(6, 17))
            c.line([(px, py), twig], (112, 140, 184), 1.4)
            c.ellipse(twig[0], twig[1], 2.4, 2.4, (240, 250, 255))
        c.line([(px, py + 2) for px, py in pts], (232, 244, 255), size * 0.025)

def snow_far():
    c = Canvas(FAR[0], FAR[1], FAR[2], BOTTOM); rng = random.Random("snow far")
    peaks(c, rng, 40, 6, 430, rgb("7c9cc8"), rgb("b9d0ec"), (rgb("c4d8f2"), rgb("ffffff")))
    a = c.take()
    y = ridge(c, rng, 60, 40)
    for x in spots(rng, c.units_w, 56):
        pine(c, rng, x, y(x) - 10, rng.uniform(50, 120), rgb("5b7ca4"), ramp(rgb("6a8cb4"), rgb("8aabcc"), rgb("cfe2f2")), W_SNOW)
    ground(c, y, W_DRIFT[2], W_DRIFT[1], 200)
    c.depth([(a, W_AIR, 0.18), (c.take(), W_AIR, 0.22)])
    mist(c, W_AIR, 180, -110, 0.85)
    finish(c, "snow_far", 0.08, 1.2, 37)

def snow_mid():
    c = Canvas(MID[0], MID[1], MID[2], BOTTOM); rng = random.Random("snow mid")
    y = ridge(c, rng, 12, 30)
    for x in spots(rng, c.units_w, 17):
        pine(c, rng, x, y(x), rng.uniform(150, 310), rgb("22405e"), W_PINE, W_SNOW)
    drift(c, rng, ridge(c, rng, 4, 24), W_DRIFT)
    back = c.take()
    y = ridge(c, rng, -48, 24)
    frozen_fall(c, rng, c.units_w * 0.63, 250, -60, 74)
    for x in [p for p in spots(rng, c.units_w, 9) if abs(p - c.units_w * 0.63) > 150]:
        pine(c, rng, x, y(x), rng.uniform(220, 420), rgb("1a2f4a"), W_PINE, W_SNOW, rng.uniform(0.22, 0.3))
    for x in spots(rng, c.units_w, 4):
        for k in sorted(range(6), key=lambda _: rng.random()):
            crystal(c, rng, x + (k - 2.5) * 17, y(x) - 14, rng.uniform(40, 150) * (1 - abs(k - 2.5) / 5), rng.uniform(18, 30), (k - 2.5) * 0.09)
    drift(c, rng, y, W_DRIFT)
    middle = c.take()
    y = ridge(c, rng, -104, 22)
    drift(c, rng, y, W_DRIFT)
    for x in spots(rng, c.units_w, 22):
        kind = rng.random()
        if kind < 0.35: rock(c, rng, x, y(x) - 16, rng.uniform(44, 100), rng.uniform(30, 60), rgb("2c4266"), rgb("9ab2d4"), W_SNOW)
        elif kind < 0.65: pine(c, rng, x, y(x) - 10, rng.uniform(55, 105), rgb("1a2f4a"), W_PINE, W_SNOW, 0.32)
        else: frost_bush(c, rng, x, y(x) - 2, rng.uniform(30, 62))
    front = c.take()
    c.depth([(back, W_AIR, 0.56), (middle, W_AIR, 0.34), (front, W_AIR, 0.08)])
    mist(c, W_AIR, -40, -340, 0.62)
    finish(c, "snow_mid", 0.12, 0.5, 41)

def snow_near():
    c = Canvas(NEAR[0], NEAR[1], NEAR[2], BOTTOM); rng = random.Random("snow near")
    sheets = []
    for level, size, count in ((-118, 1.0, 24), (-215, 1.2, 20), (-312, 1.3, 18)):
        y = ridge(c, rng, level, 28)
        drift(c, rng, y, (rgb("5c7cab"), rgb("88a9d4"), rgb("d3e4f8")))
        for x in spots(rng, c.units_w, count):
            kind = rng.random()
            if kind < 0.28: rock(c, rng, x, y(x) - 30, rng.uniform(64, 140) * size, rng.uniform(40, 74), rgb("1c2e50"), rgb("7590bc"), W_SNOW)
            elif kind < 0.52:
                for k in range(rng.randint(2, 4)):
                    crystal(c, rng, x + (k - 1.5) * 20, y(x) - 26, rng.uniform(34, 96) * size, rng.uniform(17, 28), (k - 1.5) * 0.15,
                            ((58, 104, 166), (112, 178, 228), (214, 246, 255)))
            elif kind < 0.74: pine(c, rng, x, y(x) - 30, rng.uniform(70, 140) * size, rgb("10203a"), W_PINE[:7], W_SNOW, 0.34)
            elif kind < 0.9: frost_bush(c, rng, x, y(x) - 14, rng.uniform(40, 72) * size)
        sheets.append(c.take())
    c.depth([(sheets[0], W_AIR, 0.0), (sheets[1], rgb("33507c"), 0.16), (sheets[2], rgb("33507c"), 0.34)])
    finish(c, "snow_near", 0.14, 0.6, 43)

# ---------------------------------------------------------------- landmarks and foreground

def giant_mushrooms(c, rng, caps, stem, glow=None):
    for dx, h, cap in ((70, 130, caps[1]), (170, 170, caps[2]), (115, 265, caps[0])):
        mushroom(c, rng, dx, 8, h, cap, stem, rng.uniform(-0.08, 0.08), glow and cap, (255, 248, 232))

def forest_props():
    def hero_0(c, rng):  # an ancient trunk
        trunk(c, rng, 120, 6, 290, 74, *F_WOOD, 0.02)
        c.ellipse(116, 92, 15, 27, rgb("170d14")); c.ellipse(112, 90, 11, 22, rgb("2a1720"))
        for x, y, r in ((72, 270, 54), (170, 280, 58), (120, 312, 62)):
            clump(c, rng, x, y, r, r * 0.62, F_LEAF, 14)
        for x in (60, 88, 160, 190): vine(c, rng, x, 262, rng.uniform(90, 190), F_LEAF, 13, rgb("ffd6f0"))
        for x in (62, 180): fern(c, rng, x, 8, 54, F_MOSS)
    def hero_1(c, rng):
        giant_mushrooms(c, rng, (rgb("e4573f"), rgb("f2a83c"), rgb("d9708e")), (236, 222, 196))
        for x in (50, 130, 195): fern(c, rng, x, 6, 46, F_MOSS)
    def hero_2(c, rng):  # a ruin taken back by the forest
        def stone(x, y, w, h):
            c.polygon([(x - w / 2, y), (x + w / 2, y), (x + w / 2 - 2, y + h), (x - w / 2 + 3, y + h)], mix(*F_STONE, 0.42))
            c.polygon([(x + w * 0.12, y), (x + w / 2, y), (x + w / 2 - 2, y + h), (x + w * 0.16, y + h)], mix(*F_STONE, 0.68))
            c.line([(x - w / 2 + 3, y + h - 1), (x + w / 2 - 2, y + h - 1)], mix(*F_STONE, 0.95), 2)
            c.line([(x - w / 2, y + 1), (x + w / 2, y + 1)], F_STONE[0], 2.4)
            for _ in range(int(w * h / 45)):
                u = rng.uniform(-0.45, 0.45)
                c.stamp("dab", mix(*F_STONE, clamp(0.45 + u + rng.uniform(-0.22, 0.22))), x + u * w, y + rng.uniform(0.15, 0.85) * h, rng.uniform(4, 10), rng.uniform(-30, 30))
            if rng.random() < 0.7:
                for _ in range(16):
                    c.stamp("dab", F_MOSS[rng.randint(2, 7)], x + rng.gauss(-w * 0.2, w * 0.14), y + h - abs(rng.gauss(0, 4)), rng.uniform(5, 10), rng.uniform(-30, 30))
        stone(120, 6, 108, 24)
        for i in range(6):
            stone(120 + rng.uniform(-4, 4), 30 + i * 32, 74 - i * 2 + rng.uniform(-4, 4), 31)
        stone(122, 222, 96, 22)
        vine(c, rng, 96, 226, 170, F_LEAF, 13, rgb("fff2a8")); vine(c, rng, 148, 190, 140, F_LEAF, 12)
        clump(c, rng, 120, 240, 52, 30, F_MOSS, 12)
        for x in (70, 112, 165, 190): flower(c, rng, x, 8, rng.uniform(30, 70), rgb("ff9ec4"), (255, 190, 60), F_MOSS[3], 10)
    def fg(c, rng, variant):
        dark = ramp(rgb("04161a"), rgb("123c28"), rgb("5c9c34"))
        for x in (62, 150): fern(c, rng, x + variant * 8, 4, rng.uniform(70, 104), dark, 9)
        clump(c, rng, 108, 12, 70, 28, dark, 15)
        if variant == 1:
            for x, h in ((150, 66), (170, 42)): mushroom(c, rng, x, 6, h, rgb("a8342e"), (190, 176, 150))
        if variant == 2:
            for x in (90, 120, 170): flower(c, rng, x, 6, rng.uniform(56, 96), rgb("e8d8ff"), (255, 190, 60), dark[5], 11)
        for x in (50, 100, 160, 195): grass(c, rng, x, 6, rng.uniform(30, 60), dark, 10, 14)
    def top(c, rng, variant):
        dark = ramp(rgb("0a2a24"), rgb("205c34"), rgb("8cc444"))
        branch(c, 10, 4, 228, -14 - variant * 16, rgb("2c1c22"), 13, -0.12)
        for x in (36, 78, 122, 168, 204):
            clump(c, rng, x, -16 - rng.uniform(0, 14), rng.uniform(26, 38), rng.uniform(15, 24), dark, 14)
        for x in (58, 112, 150, 190):
            vine(c, rng, x + variant * 7, -24, rng.uniform(46, 140), dark, 12, rgb("ffe9a0") if variant else None)
    return hero_0, hero_1, hero_2, fg, top

def sunset_props():
    def hero_0(c, rng):
        acacia(c, rng, 120, 6, 270, S_LEAF, S_WOOD)
        for x in (70, 170): plume(c, rng, x, 8, 86, S_DUSK[4], S_GOLD[3:])
    def hero_1(c, rng):
        arch(c, rng, 120, 8, 160, 228, rgb("34102f"), rgb("d17a5a"))
        vine(c, rng, 70, 200, 110, S_LEAF, 11); vine(c, rng, 148, 236, 84, S_LEAF, 11)
        for x in (44, 196): clump(c, rng, x, 20, 38, 22, S_DUSK, 12)
    def hero_2(c, rng):
        mesa(c, rng, 126, 6, 108, 300, rgb("46174a"), rgb("e08a66"))
        mesa(c, rng, 62, 6, 62, 150, rgb("3c1242"), rgb("c4705e"))
        for x in (50, 110, 170, 196): grass(c, rng, x, 10, rng.uniform(40, 72), S_GOLD, 16, 16)
        clump(c, rng, 180, 34, 34, 24, S_LEAF, 12)
    def fg(c, rng, variant):
        dark = ramp(rgb("150416"), rgb("3c0f2e"), rgb("d0603a"))
        for x in (56, 120, 184):
            if (x // 60 + variant) % 3 == 0: fern(c, rng, x, 4, rng.uniform(62, 90), dark, 9)
            else: plume(c, rng, x, 6, rng.uniform(70, 108), dark[2], dark[3:])
        clump(c, rng, 112, 8, 76, 24, dark, 14)
        for x in (44, 96, 150, 196): grass(c, rng, x, 6, rng.uniform(30, 66), dark, 11, 15)
    def top(c, rng, variant):
        dark = ramp(rgb("2a0a2c"), rgb("802a38"), rgb("ffb04a"))
        branch(c, 8, 2, 232, -20 - variant * 14, rgb("24081f"), 12, -0.1)
        for x in (44, 92, 140, 190):
            for k in range(2):
                clump(c, rng, x + rng.uniform(-16, 16), -16 - k * 13 - rng.uniform(0, 12), rng.uniform(26, 40), rng.uniform(10, 17), dark, 12)
        for x in (70, 166): vine(c, rng, x + variant * 12, -34, rng.uniform(40, 90), dark, 10)
    return hero_0, hero_1, hero_2, fg, top

def night_props():
    def hero_0(c, rng):
        willow(c, rng, 120, 6, 285, N_LEAF, N_WOOD, 22)
        for _ in range(16):
            x, y = rng.uniform(34, 206), rng.uniform(110, 240)
            c.glow(x, y, 13, rgb("8ff6ff"), 0.8); c.ellipse(x, y, 2.4, 3.4, (235, 255, 255))
    def hero_1(c, rng):
        giant_mushrooms(c, rng, (rgb("5668d8"), rgb("8a58d0"), rgb("2fa8b8")), (168, 196, 232), True)
        for x in (48, 190): bells(c, rng, x, 8, 66, GLOWS[0], N_LEAF[5])
    def hero_2(c, rng):  # standing stones with a quiet light
        for x, h, w in ((62, 130, 44), (178, 160, 48), (118, 235, 62)):
            c.glow(x, h * 0.6, w * 1.5, rgb("7a8cff"), 0.34)
            rock(c, rng, x, 4, w, h, rgb("10183c"), rgb("7488b4"), N_DEEP[3:8])
            for k in range(4):
                yy = h * (0.25 + 0.13 * k)
                c.glow(x, yy, 11, rgb("7ffcff"), 0.75)
                c.line([(x - 6, yy - 4), (x + rng.uniform(-3, 3), yy + 6), (x + 6, yy - 1)], (190, 255, 255), 2.4)
        for x in (36, 100, 160, 205): grass(c, rng, x, 8, rng.uniform(26, 46), N_LEAF, 12, 14)
    def fg(c, rng, variant):
        dark = ramp(rgb("01030c"), rgb("08182e"), rgb("2c6c78"))
        for x in (60, 156): fern(c, rng, x + variant * 10, 4, rng.uniform(68, 100), dark, 9)
        clump(c, rng, 112, 10, 72, 26, dark, 14)
        if variant == 0: bells(c, rng, 104, 6, 100, GLOWS[0], dark[6])
        elif variant == 1:
            for x, h in ((100, 70), (130, 46), (162, 32)): mushroom(c, rng, x, 6, h, rgb("6a46b8"), (130, 160, 210), 0, GLOWS[1], (232, 255, 255))
        else: bells(c, rng, 140, 6, 90, GLOWS[3], dark[6])
    def top(c, rng, variant):
        dark = ramp(rgb("030a1c"), rgb("0d2a48"), rgb("4a98a4"))
        branch(c, 10, 2, 230, -12 - variant * 18, rgb("060a1c"), 12, -0.12)
        for x in (50, 108, 166, 206):
            clump(c, rng, x, -16, rng.uniform(26, 38), rng.uniform(13, 21), dark, 12)
        for x in (36, 64, 90, 126, 152, 182, 208):
            vine(c, rng, x + variant * 6, -20, rng.uniform(40, 145), dark, 9)
        for x in (64 + variant * 40, 182 - variant * 30):
            c.glow(x, -92, 17, rgb("9ff8ff"), 0.85); c.ellipse(x, -92, 3.2, 4.4, (240, 255, 255))
    return hero_0, hero_1, hero_2, fg, top

def snow_props():
    def hero_0(c, rng):
        pine(c, rng, 120, 4, 330, rgb("162a44"), W_PINE, W_SNOW, 0.32)
        rock(c, rng, 66, 0, 70, 40, rgb("2c4266"), rgb("9ab2d4"), W_SNOW)
    def hero_1(c, rng):
        for dx, h, w, tilt in ((-62, 120, 30, -0.25), (-34, 200, 38, -0.11), (36, 180, 36, 0.14), (66, 105, 28, 0.27), (2, 300, 52, 0.01)):
            c.glow(120 + dx, h * 0.5, w * 1.6, rgb("bff0ff"), 0.3)
            crystal(c, rng, 120 + dx, 6, h, w, tilt)
        rock(c, rng, 120, -4, 170, 42, rgb("34507a"), rgb("a8c0e0"), W_SNOW)
    def hero_2(c, rng):
        rock(c, rng, 126, 0, 170, 120, rgb("22365a"), rgb("8ca6cc"), W_SNOW)
        frost_bush(c, rng, 122, 108, 92)
        for x in range(62, 194, 14): icicle(c, rng, x + rng.uniform(-3, 3), rng.uniform(62, 88), rng.uniform(14, 38), rng.uniform(5, 9))
    def fg(c, rng, variant):
        rock(c, rng, 110 + variant * 14, -8, 150, 46 + variant * 8, rgb("14243f"), rgb("5c7aa8"), W_SNOW)
        if variant == 0:
            for k in range(3): crystal(c, rng, 148 + k * 18, 8, 74 - abs(k - 1) * 22, 20, (k - 1) * 0.2, ((40, 82, 140), (92, 160, 214), (206, 242, 255)))
        elif variant == 1: frost_bush(c, rng, 80, 20, 76)
        else: pine(c, rng, 68, 6, 108, rgb("10203a"), W_PINE[:7], W_SNOW, 0.34)
        for _ in range(260):
            x = rng.uniform(26, 214)
            y = abs(rng.gauss(0, 7)) * (1 - ((x - 120) / 100) ** 2)
            c.stamp("dab", W_SNOW[min(2, int(y / 4 + rng.random() * 1.4))], x, y, rng.uniform(12, 24), rng.uniform(-15, 15))
    def top(c, rng, variant):
        branch(c, 8, 0, 232, -26 - variant * 12, rgb("182840"), 11, -0.1)
        for x in range(30, 220, 22):
            y = -12 - (x / 232) * (18 + variant * 10)
            for _ in range(46):
                u = rng.uniform(-1, 1)
                c.stamp("needle", W_PINE[rng.randint(1, 6)], x + u * 24, y - 8 - rng.uniform(0, 24) * (1 - abs(u)), rng.uniform(15, 24), -90 + u * 62)
            c.ellipse(x, y - 1, 20, 8, W_SNOW[0]); c.ellipse(x + 2, y + 2, 17, 7, W_SNOW[2])
        for x in range(34, 220, 15):
            icicle(c, rng, x + rng.uniform(-4, 4), -30 - (x / 232) * 20, rng.uniform(16, 66), rng.uniform(5, 8))
    return hero_0, hero_1, hero_2, fg, top

PROPS = {"forest": forest_props, "sunset": sunset_props, "night": night_props, "snow": snow_props}

def props(name):
    """The landmarks and foreground pieces of one world, packed in env_<world>.atlas."""
    hero_0, hero_1, hero_2, fg, top = PROPS[name]()
    items = []
    def add(region, size, bottom, paint, blur, *args):
        c = Canvas(size[0], size[1], 240, bottom, tiles=False)
        paint(c, random.Random(f"{name} {region}"), *args)
        img = texture(c.img, 0.2, len(region)).convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")
        if blur: img = img.convert("RGBa").filter(ImageFilter.GaussianBlur(blur)).convert("RGBA")
        items.append((region, img))
    for i, paint in enumerate((hero_0, hero_1, hero_2)): add(f"hero_{i}", (480, 720), -8, paint, 0.5)
    for i in range(3): add(f"front_{i}", (480, 280), -10, fg, 1.1, i)
    for i in range(2): add(f"hang_{i}", (480, 360), -176, top, 0.9, i)
    sprites.pack(items, OUT, f"env_{name}", 2048, 1280)

WORLDS = {
    "forest": (forest_far, forest_mid, forest_near),
    "sunset": (sunset_far, sunset_mid, sunset_near),
    "night": (night_far, night_mid, night_near),
    "snow": (snow_far, snow_mid, snow_near),
}

if __name__ == "__main__":
    names = sys.argv[1:] or list(WORLDS)
    for name in names:
        sky(name)
        for paint in WORLDS[name]: paint()
        props(name)
        print("painted", name, flush=True)
    if not sys.argv[1:]:
        sprites.build(OUT)  # platforms, pickups, effects
        mascot.build(OUT)

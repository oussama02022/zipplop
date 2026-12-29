#!/usr/bin/env python3
"""Paints all the game art (original, generated): backgrounds here, sprites in sprites.py. Run from the repo root."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import sprites

OUT = "app/src/main/assets/"
W = H = 1024

def rgb(h): return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def layer(w=W, h=H, fill=(0, 0, 0)): return Image.new("RGBA", (w, h), fill + (0,))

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
    a = np.asarray(img, dtype=np.float32).copy()
    n = noise(img.width, img.height, 48, seed) * 0.6 + noise(img.width, img.height, 12, seed + 1) * 0.4
    a[..., :3] *= (1 + (n - 0.5) * amount)[..., None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")

def wrap_blur(img, radius):
    t = Image.new("RGBA", (img.width * 3, img.height))
    for i in range(3): t.paste(img, (i * img.width, 0))
    return t.filter(ImageFilter.GaussianBlur(radius)).crop((img.width, 0, img.width * 2, img.height))

def mist(img, color, top, bottom, strength):
    a = np.zeros((img.height, img.width, 4), np.uint8)
    ramp = np.clip((np.arange(img.height) - top) / (bottom - top), 0, 1)
    n = noise(img.width, img.height, 160, 77)
    a[..., :3] = color
    a[..., 3] = (ramp[:, None] * (0.55 + 0.45 * n) * strength * 255).astype(np.uint8)
    over = Image.fromarray(a, "RGBA")
    # mist only tints what is already painted
    alpha = img.getchannel("A")
    out = Image.alpha_composite(img, over); out.putalpha(alpha)
    return out

def ridge(rng, base, amp, rough):
    k = [(rng.randint(1, 3), rng.random() * 6.28, 1.0), (rng.randint(4, 8), rng.random() * 6.28, 0.45),
         (rng.randint(14, 24), rng.random() * 6.28, rough)]
    return [base + amp * sum(s * math.sin(2 * math.pi * f * x / W + p) for f, p, s in k) for x in range(W + 1)]

def hill(img, ys, top, bottom):
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon([(x, y) for x, y in enumerate(ys)] + [(W, H), (0, H)], fill=255)
    t = np.clip((np.arange(H) - min(ys)) / 420, 0, 1)[:, None, None]
    col = np.array(top) * (1 - t) + np.array(bottom) * t
    g = Image.fromarray(np.broadcast_to(col, (H, W, 3)).astype(np.uint8), "RGB").convert("RGBA")
    g.putalpha(mask)
    img.alpha_composite(g)

def wrapped(draw_fn, x):
    for dx in (-W, 0, W): draw_fn(x + dx)

def leaves(d, rng, cx, cy, rx, ry, dark, light, count, size):
    """A crown of foliage: many dabs, lighter towards the upper left."""
    dabs = []
    for _ in range(count):
        a, r = rng.random() * 6.283, math.sqrt(rng.random())
        x, y = cx + math.cos(a) * r * rx, cy + math.sin(a) * r * ry
        lit = min(1, max(0, 0.5 - (y - cy) / ry * 0.55 - (x - cx) / rx * 0.25 + rng.uniform(-0.18, 0.18)))
        dabs.append((lit, x, y, size * rng.uniform(0.6, 1.3)))
    for lit, x, y, s in sorted(dabs):
        c = mix(dark, light, lit) + (255,)
        for dx in (-W, 0, W):
            d.ellipse([x + dx - s, y - s * 0.7, x + dx + s, y + s * 0.7], fill=c)

def tree(d, rng, x, base, height, trunk, dark, light):
    w = height * 0.045
    def stem(px):
        d.polygon([(px - w, base + 60), (px - w * 0.45, base - height * 0.7), (px + w * 0.45, base - height * 0.7),
                   (px + w, base + 60)], fill=trunk + (255,))
        for side in (-1, 1):
            y = base - height * rng.uniform(0.35, 0.55)
            d.line([(px, y), (px + side * height * 0.16, y - height * 0.18)], fill=trunk + (255,), width=max(2, int(w * 0.5)))
    wrapped(stem, x)
    top = base - height * 0.78
    for ox, oy, s in ((-0.17, 0.08, 0.72), (0.18, 0.05, 0.75), (0, -0.12, 1.0)):
        leaves(d, rng, x + ox * height, top + oy * height, height * 0.23 * s, height * 0.19 * s,
               dark, light, int(150 * s), height * 0.028)

def pine(d, rng, x, base, height, dark, light):
    for i in range(int(height * 1.6)):
        t = rng.random()
        half = (1 - t) * height * 0.24 * (0.75 + 0.25 * math.sin(t * 28))
        u = rng.uniform(-1, 1)
        px, py = x + u * half, base - t * height + abs(u) * 8
        c = mix(dark, light, max(0, min(1, 0.45 - u * 0.4 + rng.uniform(-0.2, 0.2)))) + (255,)
        s = 3 + (1 - t) * height * 0.025
        for dx in (-W, 0, W): d.ellipse([px + dx - s, py - s * 0.5, px + dx + s, py + s * 0.5], fill=c)

# name: sky top, sky horizon, sun, mist, far, mid dark, mid light, near dark, near light, trunk, kind
WORLDS = {
    "forest": ("3f8fd6", "f4e7b8", "fff6c9", "cfe6d6", "86b4b4", "24593f", "8fbf4d", "0e2f24", "3f7a35", "4a3628", "tree"),
    "sunset": ("4a2f78", "ffb36b", "ffe29a", "f2a98c", "b0708f", "5a2448", "e0803f", "2a0f2a", "8a3a45", "3a1c24", "tree"),
    "night":  ("050a24", "2f4d86", "eef4ff", "4a6aa0", "31497c", "0f2244", "3f6f8f", "060f24", "1c3a52", "141c30", "pine"),
    "snow":   ("6f9fd0", "e8f1fb", "ffffff", "eef5ff", "a9c2dc", "37607a", "d6e8f2", "1f3d55", "9dbdd3", "3d3f4a", "pine"),
}

def sky(name, v):
    top, hor, sun = rgb(v[0]), rgb(v[1]), rgb(v[2])
    w, h = 512, 1024
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip(y / (h * 0.72), 0, 1)[..., None] ** 1.3
    a = np.array(top) * (1 - t) + np.array(hor) * t
    sx, sy = w * 0.74, h * (0.2 if name in ("night", "forest", "snow") else 0.5)
    d = np.hypot(x - sx, y - sy)
    glow = np.exp(-d / 130)[..., None] * 0.75
    a = a * (1 - glow) + np.array(sun) * glow
    disc = np.clip(30 - d, 0, 1)[..., None]
    a = a * (1 - disc) + np.array(sun) * disc
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    over = layer(w, h); od = ImageDraw.Draw(over); rng = random.Random(name)
    if name == "night":
        for _ in range(260):
            px, py, r = rng.random() * w, rng.random() * h * 0.6, rng.choice([0.6, 0.8, 1.0, 1.6])
            od.ellipse([px - r, py - r, px + r, py + r], fill=(255, 255, 255, rng.randint(90, 230)))
    else:
        rays = layer(w, h); rd = ImageDraw.Draw(rays)
        for i in range(9):
            a0 = 0.35 + i * 0.3 + rng.uniform(-0.08, 0.08)
            rd.polygon([(sx, sy), (sx + math.cos(a0) * 1200, sy + math.sin(a0) * 1200),
                        (sx + math.cos(a0 + 0.09) * 1200, sy + math.sin(a0 + 0.09) * 1200)], fill=sun + (38,))
        over.alpha_composite(rays.filter(ImageFilter.GaussianBlur(9)))
    img.alpha_composite(over)
    img.convert("RGB").save(OUT + f"{name}_sky.png", optimize=True)

def far(name, v):
    fog, col = rgb(v[3]), rgb(v[4])
    rng = random.Random(name + "far"); img = layer(fill=mix(col, fog, 0.45))
    hill(img, ridge(rng, 500, 75, 0.14), mix(col, fog, 0.45), fog)
    hill(img, ridge(rng, 600, 55, 0.10), col, mix(col, fog, 0.7))
    img = texture(img, 0.16, 3)
    img = mist(img, fog, 520, 900, 0.85)
    wrap_blur(img, 2.2).save(OUT + f"{name}_far.png", optimize=True)

def forest_band(name, v, which):
    fog = rgb(v[3]); near = which == "near"
    dark, light = (rgb(v[7]), rgb(v[8])) if near else (rgb(v[5]), rgb(v[6]))
    trunk = rgb(v[9])
    rng = random.Random(name + which); img = layer(fill=mix(dark, light, 0.4)); d = ImageDraw.Draw(img)
    base = 900 if near else 720
    ys = ridge(rng, base, 22 if near else 34, 0.12)
    n = 9 if near else 17
    for i in range(n):
        x = (i + rng.uniform(-0.3, 0.3)) * W / n
        hgt = rng.uniform(70, 150) if near else rng.uniform(150, 290)
        y = ys[int(x) % W] + 15
        if v[10] == "tree": tree(d, rng, x, y, hgt, trunk, dark, light)
        else: pine(d, rng, x, y, hgt * 1.15, dark, light)
    hill(img, ys, mix(dark, light, 0.45), dark)
    d = ImageDraw.Draw(img)
    for _ in range(90 if near else 60):          # bushes
        x = rng.random() * W; y = ys[int(x)] + rng.uniform(0, 45)
        leaves(d, rng, x, y, rng.uniform(16, 36), rng.uniform(9, 20), dark, light, 28, 5)
    for _ in range(700):                         # grass blades
        x = rng.random() * W; y = ys[int(x)] + rng.uniform(-2, 70)
        c = mix(dark, light, rng.random()) + (255,)
        d.line([(x, y), (x + rng.uniform(-5, 5), y - rng.uniform(7, 18))], fill=c, width=2)
    img = texture(img, 0.3, 11 if near else 7)
    img = mist(img, fog, 640 if not near else 920, 1000, 0.75 if not near else 0.3)
    wrap_blur(img, 1.6 if near else 0.8).save(OUT + f"{name}_{which}.png", optimize=True)

for name, v in WORLDS.items():
    sky(name, v); far(name, v); forest_band(name, v, "mid"); forest_band(name, v, "near")
sprites.build(OUT)  # hero, platforms, pickups, effects

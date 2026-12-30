#!/usr/bin/env python3
"""Paints the nature layers of the game (original art, generated). Run from the repo root."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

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

def save_layer(img, path):
    box = img.getchannel("A").point(lambda a: 255 if a > 2 else 0).getbbox()
    img.crop((0, max(0, box[1] - 4), img.width, img.height)).save(path, optimize=True)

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
    sx, sy = w * 0.88, h * (0.235 if name in ("night", "forest", "snow") else 0.36)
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
    save_layer(wrap_blur(img, 2.2), OUT + f"{name}_far.png")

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
    save_layer(wrap_blur(img, 1.6 if near else 0.8), OUT + f"{name}_{which}.png")

def pillar(i):
    """Rock column of irregular bevelled stones, lit from the upper left."""
    w, h = 256, 1024
    rng = random.Random(100 + i)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    wx = x + (noise(w, h, 40, i * 7 + 1) - 0.5) * 34
    wy = y + (noise(w, h, 40, i * 7 + 2) - 0.5) * 34
    seeds = []
    row = -30.0
    while row < h + 60:
        cx = rng.uniform(-40, 40)
        while cx < w + 60:
            seeds.append((cx, row + rng.uniform(-24, 24), rng.uniform(0.82, 1.14), rng.uniform(-1, 1)))
            cx += rng.uniform(75, 130)
        row += rng.uniform(58, 86)
    d1 = np.full((h, w), 1e9, np.float32); d2 = d1.copy()
    tone = np.ones_like(d1); warm = np.zeros_like(d1); ox = np.zeros_like(d1); oy = np.zeros_like(d1)
    for sx, sy, t, wm in seeds:
        d = np.hypot(wx - sx, (wy - sy) * 1.35)
        closer = d < d1
        d2 = np.where(closer, d1, np.minimum(d2, d))
        d1 = np.where(closer, d, d1)
        tone = np.where(closer, t, tone); warm = np.where(closer, wm, warm)
        ox = np.where(closer, wx - sx, ox); oy = np.where(closer, wy - sy, oy)
    edge = d2 - d1
    n = noise(w, h, 24, i * 7 + 3) * 0.55 + noise(w, h, 6, i * 7 + 4) * 0.45
    a = np.array(rgb("8c7868"), np.float32) * (tone * (0.72 + n * 0.55))[..., None]
    a[..., 0] *= 1 + warm * 0.07; a[..., 2] *= 1 - warm * 0.07
    bevel = np.clip(1 - edge / 16, 0, 1)
    facing = np.clip(-(ox + oy) / 70, -1, 1)
    a *= (1 + bevel * facing * 0.45)[..., None]
    gap = np.clip((6 - edge) / 4, 0, 1)[..., None]
    a = a * (1 - gap) + np.array(rgb("2b211c"), np.float32) * gap
    a *= ((1.16 - 0.6 * (x / w) ** 1.5) * (1.04 - 0.38 * (y / h)))[..., None]
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(9 + i):                       # moss, mostly near the top
        mx, my = rng.random() * w, rng.random() ** 2.2 * h * 0.55
        for _ in range(70):
            px, py, r = mx + rng.gauss(0, 17), my + rng.gauss(0, 10), rng.uniform(2, 5.5)
            d.ellipse([px - r, py - r, px + r, py + r], fill=mix(rgb("274a1e"), rgb("86a93f"), rng.random()) + (200,))
    for _ in range(1 + i % 3):                   # hanging vines
        px, py = rng.uniform(20, w - 20), 0.0
        for _ in range(rng.randint(14, 44)):
            nx, ny = px + rng.uniform(-5, 5), py + 11
            d.line([(px, py), (nx, ny)], fill=(46, 76, 34, 255), width=3)
            side = rng.choice([-1, 1])
            d.ellipse([nx + side * 5 - 7, ny - 4, nx + side * 5 + 7, ny + 5], fill=mix(rgb("365f26"), rgb("8fb645"), rng.random()) + (255,))
            px, py = nx, ny
    mask = Image.new("L", (w, h), 0); md = ImageDraw.Draw(mask)
    left = [(rng.uniform(0, 15), yy) for yy in range(0, h + 40, 40)]
    right = [(w - rng.uniform(1, 16), yy) for yy in range(0, h + 40, 40)]
    md.polygon(left + right[::-1], fill=255)
    img.putalpha(mask.filter(ImageFilter.GaussianBlur(0.8)))
    img.save(OUT + f"rock{i}.png", optimize=True)

def save_small(img, name, size):
    img.resize(size, Image.LANCZOS).save(OUT + name, optimize=True)

def radial(name, size, fn):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    r = np.hypot(x - size / 2 + 0.5, y - size / 2 + 0.5) / (size / 2)
    a = (np.clip(fn(r), 0, 1) * 255).astype(np.uint8)
    w = np.full_like(a, 255)
    Image.fromarray(np.dstack([w, w, w, a]), "RGBA").save(OUT + name)

def shade(mask, top, bottom, outline, width):
    """Fills a shape with a vertical gradient, a soft rim light and a dark outline."""
    w, h = mask.size
    box = mask.getbbox()
    t = np.clip((np.arange(h) - box[1]) / max(1, box[3] - box[1]), 0, 1)[:, None, None]
    col = np.array(rgb(top)) * (1 - t) + np.array(rgb(bottom)) * t
    fill = Image.fromarray(np.broadcast_to(col, (h, w, 3)).astype(np.uint8), "RGB").convert("RGBA")
    fill.putalpha(mask)
    out = Image.new("RGBA", (w, h), rgb(outline) + (0,))
    edge = Image.new("RGBA", (w, h), rgb(outline) + (255,))
    edge.putalpha(mask.filter(ImageFilter.MaxFilter(width * 2 + 1)))
    out.alpha_composite(edge); out.alpha_composite(fill)
    return out

def shape(size, fn):
    m = Image.new("L", size, 0); fn(ImageDraw.Draw(m)); return m

def sprites():
    radial("glow.png", 128, lambda r: (1 - r).clip(0) ** 1.8)
    radial("dot.png", 64, lambda r: (1 - r) * 4)
    # coin: rim, face and a star
    c = shade(shape((256, 256), lambda d: d.ellipse([14, 14, 242, 242], fill=255)), "ffe566", "d98a10", "7a4a08", 6)
    c.alpha_composite(shade(shape((256, 256), lambda d: d.ellipse([52, 52, 204, 204], fill=255)), "e39a16", "ffd84a", "a86a0c", 4))
    star = [(128 + math.sin(k * math.pi / 5) * (62 if k % 2 == 0 else 27), 130 - math.cos(k * math.pi / 5) * (62 if k % 2 == 0 else 27)) for k in range(10)]
    c.alpha_composite(shade(shape((256, 256), lambda d: d.polygon(star, fill=255)), "fff6b8", "f5b522", "a86a0c", 3))
    save_small(c, "coin.png", (64, 64))
    # orb: grey glass, tinted in the game
    s = 128
    y, x = np.mgrid[0:s, 0:s].astype(np.float32); u, v = (x - 64) / 62, (y - 64) / 62; r = np.hypot(u, v)
    g = 0.62 + 0.38 * np.clip(1 - np.hypot(u + 0.3, v + 0.35), 0, 1) + 0.3 * np.clip((r - 0.7) / 0.3, 0, 1)
    spot = np.exp(-(((u + 0.33) / 0.2) ** 2 + ((v + 0.4) / 0.15) ** 2))
    g = np.clip(g + spot, 0, 1) * 255
    Image.fromarray(np.dstack([g, g, g, np.clip((1 - r) * 40, 0, 1) * 255]).astype(np.uint8), "RGBA").save(OUT + "orb.png")
    # hats: all 256 x 192
    def hat(name, parts):
        img = Image.new("RGBA", (256, 192))
        for fn, top, bottom, line in parts: img.alpha_composite(shade(shape((256, 192), fn), top, bottom, line, 5))
        save_small(img, name, (128, 96))
    hat("hat_cap.png", [
        (lambda d: d.rounded_rectangle([100, 128, 244, 160], 16, fill=255), "e8423c", "a81e22", "5c0d12"),
        (lambda d: d.pieslice([28, 40, 196, 244], 180, 360, fill=255), "ff6a55", "c4262a", "5c0d12"),
        (lambda d: d.ellipse([96, 28, 128, 54], fill=255), "ffd9d2", "e8423c", "5c0d12")])
    hat("hat_crown.png", [
        (lambda d: d.polygon([(34, 160), (26, 46), (82, 100), (128, 24), (174, 100), (230, 46), (222, 160)], fill=255), "fff08a", "e09a12", "7a4a08"),
        (lambda d: d.rounded_rectangle([34, 130, 222, 170], 10, fill=255), "ffd23c", "c07c0c", "7a4a08"),
        (lambda d: d.ellipse([108, 132, 148, 168], fill=255), "ff7a86", "c4123c", "6a0a22"),
        (lambda d: [d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=255) for x, y in ((26, 46), (128, 26), (230, 46))], "fff6c0", "f0a818", "7a4a08")])
    hat("hat_bow.png", [
        (lambda d: d.polygon([(128, 96), (34, 36), (22, 96), (34, 160)], fill=255), "ff5c94", "c4155c", "6a0832"),
        (lambda d: d.polygon([(128, 96), (222, 36), (234, 96), (222, 160)], fill=255), "ff5c94", "c4155c", "6a0832"),
        (lambda d: d.rounded_rectangle([100, 66, 156, 126], 22, fill=255), "ff8ab4", "e0246e", "6a0832")])
    hat("hat_glasses.png", [
        (lambda d: d.rectangle([104, 84, 152, 96], fill=255), "3a3a48", "14141c", "05050a"),
        (lambda d: [d.rounded_rectangle(b, 26, fill=255) for b in ([20, 62, 118, 138], [138, 62, 236, 138])], "4a4e6a", "0c0c16", "05050a"),
        (lambda d: [d.polygon([(x, 74), (x + 22, 74), (x - 4, 118), (x - 14, 108)], fill=255) for x in (58, 176)], "c8d4ff", "7884b8", "3a3e5a")])
    # wooden barrier 18 x 276 game units
    w, h = 72, 1104
    rng = random.Random(5)
    n = noise(8, h // 8, 2, 55)
    grain = np.asarray(Image.fromarray((noise(w, h // 12, 4, 56) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    x = np.arange(w, dtype=np.float32)[None, :]
    a = np.array(rgb("9a6434"), np.float32) * ((0.65 + grain * 0.7) * (1.25 - 0.55 * np.abs(x / w - 0.35) * 1.6))[..., None]
    wall = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(wall)
    for yy in range(96, h, 128): d.line([(0, yy + rng.uniform(-8, 8)), (w, yy + rng.uniform(-8, 8))], fill=(48, 28, 14, 255), width=7)
    for yy in (170, 760):
        d.rectangle([0, yy, w, yy + 54], fill=(62, 62, 74, 255)); d.line([(0, yy + 5), (w, yy + 5)], fill=(150, 150, 168, 255), width=6)
        for bx in (16, 56): d.ellipse([bx - 7, yy + 22, bx + 7, yy + 36], fill=(176, 176, 190, 255))
    d.rectangle([0, 0, w - 1, h - 1], outline=(46, 26, 12, 255), width=5)
    wall.save(OUT + "wall.png", optimize=True)
    # spring pad 56 x 26 game units
    sp = Image.new("RGBA", (224, 104))
    for yy in (44, 62, 80):
        sp.alpha_composite(shade(shape((224, 104), lambda d: d.line([(56, yy + 16), (168, yy)], fill=255, width=12)), "eef2fa", "8a92a8", "343a4c", 3))
    sp.alpha_composite(shade(shape((224, 104), lambda d: d.rounded_rectangle([8, 8, 216, 46], 19, fill=255)), "ff7a68", "c4202a", "62101a", 4))
    save_small(sp, "spring.png", (112, 52))
    # rounded button / panel, stretched as a nine-patch and tinted
    b = shade(shape((192, 192), lambda d: d.rounded_rectangle([6, 6, 186, 186], 56, fill=255)), "ffffff", "b8b8b8", "606060", 4)
    save_small(b, "ui.png", (96, 96))

def grass(out="grass.png", snow=False):
    """Grassy cap. The walking surface is 40 px below the top of the image."""
    w, h = 256, 96
    rng = random.Random(9); img = layer(w, h, rgb("3c6e26")); d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 38, w - 2, 66], 13, fill=rgb("4f8a2c") + (255,))
    for _ in range(520):
        x, y = rng.uniform(8, w - 8), rng.uniform(40, 70)
        c = mix(rgb("2f6322"), rgb("a8d24a"), max(0, min(1, (66 - y) / 30 + rng.uniform(-0.25, 0.25))))
        r = rng.uniform(2.5, 5)
        d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=c + (255,))
    for _ in range(230):                         # blades up and hanging down
        x = rng.uniform(6, w - 6); c = mix(rgb("3c7426"), rgb("c4e45c"), rng.random()) + (255,)
        d.line([(x, 44), (x + rng.uniform(-5, 5), rng.uniform(27, 40))], fill=c, width=2)
        if rng.random() < 0.45:
            d.line([(x, 62), (x + rng.uniform(-4, 4), rng.uniform(70, 92))], fill=mix(c[:3], (20, 50, 20), 0.45) + (255,), width=2)
    for _ in range(9):                           # little flowers
        x, y = rng.uniform(16, w - 16), rng.uniform(33, 46)
        col = rng.choice(["ffffff", "ffd94a", "ff8fb0"])
        d.ellipse([x - 3.5, y - 3.5, x + 3.5, y + 3.5], fill=rgb(col) + (255,))
        d.ellipse([x - 1.3, y - 1.3, x + 1.3, y + 1.3], fill=(230, 140, 20, 255))
    if snow:
        a = np.asarray(img, dtype=np.float32).copy()
        k = np.clip((70 - np.arange(h)) / 24, 0, 1)[:, None, None]
        lum = a[..., :3].mean(axis=2, keepdims=True)
        white = np.clip(np.array([190.0, 208, 232]) + lum * 0.4, 0, 255)
        a[..., :3] = a[..., :3] * (1 - k) + white * k
        img = Image.fromarray(a.astype(np.uint8), "RGBA")
    img.save(OUT + out, optimize=True)

def jelly():
    """Grey shaded body (tinted per skin in the game) and a separate glossy highlight."""
    s = 256
    y, x = np.mgrid[0:s, 0:s].astype(np.float32)
    u, v = (x - 128) / 122, (y - 128) / 122
    # a little flatter at the bottom, like a resting drop
    r = np.sqrt(u * u + (v * np.where(v > 0, 1.08, 1.0)) ** 2)
    light = np.clip(1.08 - np.hypot(u + 0.35, v + 0.42) * 0.38, 0.45, 1)
    rim = np.clip((r - 0.78) / 0.22, 0, 1)
    under = np.exp(-(((u - 0.15) / 0.55) ** 2 + ((v - 0.66) / 0.2) ** 2)) * 0.3
    g = np.clip((light * (1 - rim * 0.45) + under) * 255, 0, 255)
    alpha = np.clip((1 - r) * 90, 0, 1) * 255
    Image.fromarray(np.dstack([g, g, g, alpha]).astype(np.uint8), "RGBA").save(OUT + "jelly.png")
    spot = np.exp(-((((u + 0.42) * 0.8 + (v + 0.48) * 0.6) / 0.14) ** 2 + (((v + 0.48) * 0.8 - (u + 0.42) * 0.6) / 0.25) ** 2) ** 1.5)
    dot = np.exp(-(((u - 0.45) / 0.07) ** 2 + ((v - 0.5) / 0.07) ** 2)) * 0.5
    a = np.clip((spot * 0.95 + dot) * 255, 0, 255) * (alpha / 255)
    white = np.full((s, s), 255)
    Image.fromarray(np.dstack([white, white, white, a]).astype(np.uint8), "RGBA").save(OUT + "shine.png")

for name, v in WORLDS.items():
    sky(name, v); far(name, v); forest_band(name, v, "mid"); forest_band(name, v, "near")
for i in range(5): pillar(i)
sprites()
grass(); grass("grass_snow.png", True); jelly()

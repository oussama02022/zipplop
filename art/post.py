"""Turns raw renders into game assets: atmosphere, sky, cropping."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def rgb(h): return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def noise(w, h, cell, seed):
    r = np.random.default_rng(seed)
    gw, gh = max(2, w // cell), max(2, h // cell) + 1
    g = (r.random((gh, gw)) * 255).astype(np.uint8)
    big = Image.fromarray(np.concatenate([g] * 3, axis=1)).resize((w * 3, h), Image.BICUBIC)
    return np.asarray(big.crop((w, 0, w * 2, h)), np.float32) / 255


def haze(path, out, color, amount, bottom_mist, blur=0.0, saturate=1.0):
    """Air between the viewer and the layer: the farther, the paler and softer."""
    img = Image.open(path).convert("RGBA")
    a = np.asarray(img, np.float32).copy()
    h, w = a.shape[:2]
    lum = a[..., :3].mean(axis=2, keepdims=True)
    col = lum + (a[..., :3] - lum) * saturate
    ramp = np.clip((np.arange(h) / h - 0.62) / 0.38, 0, 1)[:, None]
    k = np.clip(amount + bottom_mist * ramp * (0.6 + 0.8 * noise(w, h, 180, 5)), 0, 0.96)[..., None]
    a[..., :3] = col * (1 - k) + rgb(color) * k
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
    if blur:
        t = Image.new("RGBA", (w * 3, h))
        for i in range(3):
            t.paste(img, (i * w, 0))
        img = t.filter(ImageFilter.GaussianBlur(blur)).crop((w, 0, w * 2, h))
    box = img.getchannel("A").point(lambda v: 255 if v > 2 else 0).getbbox()
    img.crop((0, max(0, box[1] - 2), w, h)).save(out, optimize=True)


def sky(out):
    w, h = 512, 1024
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = y / h
    stops = [(0.0, "2f7fd6"), (0.35, "79bdf0"), (0.6, "d8f0e4"), (1.0, "f6efbf")]
    a = np.zeros((h, w, 3), np.float32)
    for c in range(3):
        a[..., c] = np.interp(t, [s for s, _ in stops], [rgb(v)[c] for _, v in stops])
    for cell, level, alpha, seed in ((150, 0.52, 0.85, 1), (90, 0.6, 0.6, 2)):
        n = noise(w, h, cell, seed) * 0.62 + noise(w, h, cell // 3, seed + 7) * 0.26 + noise(w, h, cell // 9, seed + 9) * 0.12
        band = np.exp(-(((t - 0.36) / 0.2) ** 2))
        cloud = np.clip((n - level) * 4, 0, 1) * band * alpha
        lit = np.clip((n - np.roll(n, 14, axis=0)) * 5 + 0.6, 0, 1)
        col = rgb("b9d3ee") * (1 - lit[..., None]) + rgb("ffffff") * lit[..., None]
        a = a * (1 - cloud[..., None]) + col * cloud[..., None]
    sx, sy = w * 0.88, h * 0.235
    d = np.hypot(x - sx, y - sy)
    glow = (np.exp(-d / 150) * 0.8)[..., None]
    a = a * (1 - glow) + rgb("fff3bd") * glow
    disc = np.clip(30 - d, 0, 1)[..., None]
    a = a * (1 - disc) + rgb("fffbe0") * disc
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    rays = Image.new("RGBA", (w, h), (255, 244, 190, 0))
    d2 = ImageDraw.Draw(rays)
    for i, (ang, wid, al) in enumerate(((1.75, 0.07, 60), (2.0, 0.12, 40), (2.3, 0.05, 55), (2.55, 0.1, 34), (2.85, 0.07, 30))):
        d2.polygon([(sx, sy), (sx + math.cos(ang) * 1400, sy + math.sin(ang) * 1400), (sx + math.cos(ang + wid) * 1400, sy + math.sin(ang + wid) * 1400)], fill=(255, 244, 190, al))
    img.alpha_composite(rays.filter(ImageFilter.GaussianBlur(12)))
    img.convert("RGB").save(out, optimize=True)


def forest(raw, out):
    sky(f"{out}/forest_sky.png")
    haze(f"{raw}/raw_far.png", f"{out}/forest_far.png", "cbe8e6", 0.48, 0.4, blur=1.4, saturate=0.85)
    haze(f"{raw}/raw_mid.png", f"{out}/forest_mid.png", "a9d6c4", 0.2, 0.3, blur=0.6, saturate=0.95)
    haze(f"{raw}/raw_near.png", f"{out}/forest_near.png", "3d7a66", 0.08, 0.12, saturate=1.05)


def preview(assets, out):
    """A phone frame composed the way the game stacks the layers."""
    W, H = 540, 1170
    s = W / 480
    f = Image.open(f"{assets}/forest_sky.png").convert("RGBA")
    k = max(W / f.width, H / f.height)
    f = f.resize((int(f.width * k), int(f.height * k))).crop((0, 0, W, H))

    def paste(name, x, y_bottom, w, h=None):
        im = Image.open(f"{assets}/{name}.png").convert("RGBA")
        h = h or w * im.height / im.width
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
        f.alpha_composite(im, (0, 0), (int(-x * s), int(-(H - (y_bottom + h) * s)), int(-x * s) + W, int(-(H - (y_bottom + h) * s)) + H)) if False else f.paste(im, (int(x * s), int(H - (y_bottom + h) * s)), im)

    for name, off in (("forest_far", -40), ("forest_mid", -250), ("forest_near", -480)):
        paste(name, off, 0, 1000)
    ground = H / s / 2 - 150
    for i, (cx, pw) in enumerate(((95, 120), (290, 85), (430, 105))):
        paste(f"forest_rock{i}", cx - pw / 2, ground - 600, pw, 600)
        gw = pw + 20
        paste("forest_grass", cx - gw / 2, ground + gw * 40 / 256 - gw * 96 / 256, gw, gw * 96 / 256)
    paste("jelly_5ee04a", 95 - 25, ground - 2, 50, 50)
    paste("face_open", 95 - 25, ground - 2, 50, 50)
    paste("hat_crown", 95 - 21, ground + 37, 42, 31.5)
    paste("coin0", 290 - 13, ground + 25, 26, 26)
    paste("spring", 430 - 26, ground - 5, 52, 24)
    f.convert("RGB").save(out)


def sheet(assets, out):
    names = [f"jelly_{c}" for c in ("5ee04a", "4aa8ff", "a678ff", "ff6f8f", "ffc83d")] + ["face_open", "face_up", "face_closed", "face_dizzy",
             "hat_cap", "hat_crown", "hat_bow", "hat_glasses", "coin0", "coin2", "spring", "orb", "forest_grass"]
    s = Image.new("RGBA", (6 * 270, 3 * 270), (120, 160, 200, 255))
    for i, n in enumerate(names):
        im = Image.open(f"{assets}/{n}.png").convert("RGBA")
        k = 256 / max(im.size)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        if n.startswith("face"):
            b = Image.open(f"{assets}/jelly_5ee04a.png").convert("RGBA").resize(im.size)
            b.alpha_composite(im)
            im = b
        s.paste(im, (i % 6 * 270 + 7, i // 6 * 270 + 7), im)
    s.convert("RGB").save(out)

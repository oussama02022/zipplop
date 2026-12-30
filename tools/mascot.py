"""Paints the mascot: layered jelly body, curl, face and hats, into mascot.png/atlas.

The body is painted as separate grey layers that the game tints from one skin colour
(base, shadow, inner light, rim), so every skin and power gets the same rich, hue-shifted
gradients. The geometry here must match Mascot.kt: in the 256 px body pictures the feet are
at y=236, the body is 216 px wide and 200 px tall.
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from sprites import SS, canvas, down, ellipse, poly, line, flat, grid, from_array, pack, rgb, S

SIZE, FEET, HALF, TALL, EQUATOR = 256, 236, 108, 200, 0.44
INK = (36, 22, 48, 255)
WHITE = (255, 255, 255)

def smooth(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def shape():
    """u, v (v = 0 at the feet, 1 at the crown) and the distance to the edge in pixels."""
    x, y = grid(SIZE, SIZE)
    u = (x - SIZE / 2) / HALF
    v = (FEET - y) / TALL
    up = v >= EQUATOR
    a = np.where(up, (v - EQUATOR) / (1 - EQUATOR), (EQUATOR - v) / EQUATOR)
    # the crown rises a little towards the curl; the bottom is fuller and flatter
    a = np.where(up, a / (1 + 0.035 * np.exp(-(u / 0.34) ** 2)), a)
    wide = np.where(up, 1.0, 1 + 0.035 * np.sin(np.pi * np.clip((EQUATOR - v) / EQUATOR, 0, 1)))
    p = np.where(up, 2.12, 2.75)
    r = (np.abs(u / wide) ** p + np.abs(a) ** p) ** (1 / p)
    gy, gx = np.gradient(r)
    d = (r - 1) / np.maximum(np.hypot(gx, gy), 1e-4)
    return u, v, np.where(r < 0.35, -80.0, d)

def layer(alpha, value=255):
    value = np.ones((SIZE, SIZE)) * value
    return from_array(np.dstack([value, value, value]), alpha)

def body():
    u, v, d = shape()
    inside = np.clip(0.5 - d, 0, 1)
    depth = np.clip(-d / 62, 0, 1)  # 0 at the edge, 1 well inside

    # base: the skin colour, very slightly see-through in the thin middle
    base = 0.90 + 0.10 * smooth(0.0, 1.0, v)
    yield "body_base", layer(inside * (1 - 0.07 * depth), base * 255)

    # shadow: away from the key light (upper right), plus a thick darker edge
    away = smooth(-0.15, 1.25, -u * 0.62 - (v - 0.5) * 0.85)
    edge = (1 - depth) ** 1.7
    shade = 0.50 * away + 0.52 * edge * smooth(-0.5, 0.7, -u * 0.5 - (v - 0.62))
    shade += 0.20 * edge
    yield "body_shade", layer(np.clip(shade, 0, 0.82) * inside)

    # light that passes through the jelly and gathers low, opposite the key
    pool = np.exp(-(((u + 0.16) / 0.66) ** 2 + ((v - 0.17) / 0.17) ** 2) ** 1.1)
    heart = np.exp(-(((u - 0.10) / 0.62) ** 2 + ((v - 0.50) / 0.34) ** 2)) * 0.30
    yield "body_glow", layer(np.clip(pool * 0.92 + heart, 0, 1) * inside * smooth(3, 16, -d))

    # rim: thin bright line on the lit side and a bounce line along the bottom
    band = np.exp(-((d + 7) / 4.2) ** 2)
    lit = smooth(0.15, 0.95, u * 0.75 + (v - 0.5) * 1.25)
    bounce = smooth(0.25, 0.95, -u * 0.5 - (v - 0.45) * 1.7)
    yield "body_rim", layer(np.clip(band * (lit * 0.95 + bounce * 0.6), 0, 1) * inside)

    # outline ring, so the silhouette reads on every background
    ring = np.clip(5.5 - d, 0, 1) * np.clip(d + 2.0, 0, 1)
    yield "body_outline", layer(ring)

    halo = np.exp(-(np.clip(d, 0, None) / 9) ** 1.4) * np.clip(d + 1, 0, 1)
    halo *= smooth(0, 8, np.minimum(*[np.minimum(g, SIZE - g) for g in grid(SIZE, SIZE)]))
    yield "body_halo", layer(halo)

    # white gloss: a big soft window reflection, a crisp spot and a thin crescent
    def blob(cu, cv, ru, rv, angle, sharp):
        c, s = math.cos(angle), math.sin(angle)
        du, dv = (u - cu) * HALF, (cv - v) * TALL
        return np.exp(-(((du * c + dv * s) / ru) ** 2 + ((-du * s + dv * c) / rv) ** 2) ** sharp)
    gloss = blob(0.47, 0.80, 31, 15, 0.66, 3.2) * 0.97
    gloss += blob(0.73, 0.62, 8, 8, 0, 3) * 0.95
    gloss += blob(0.30, 0.78, 62, 36, 0.55, 1.6) * 0.17
    crown = np.exp(-((d + 11) / 3.4) ** 2) * smooth(0.55, 1.0, v) * smooth(0.95, 0.25, u) * smooth(-0.95, -0.2, u)
    gloss += crown * 0.55
    yield "body_gloss", layer(np.clip(gloss, 0, 1) * inside)

def bubbles():
    """Small air bubbles inside the jelly. They lag behind the body as it moves."""
    x, y = grid(SIZE, SIZE)
    a = np.zeros_like(x)
    for cx, cy, r in ((55, 150, 9), (72, 198, 5), (193, 186, 7.5), (176, 208, 3.5), (48, 122, 4)):
        d = np.hypot(x - cx, y - cy)
        a += np.clip(1 - np.abs(d - r + 1.3) / 1.8, 0, 1) * 0.55 * np.clip(0.45 + (y - cy) / r, 0.2, 1)
        a += np.clip(r * 0.32 - np.hypot(x - cx - r * 0.35, y - cy + r * 0.35) + 0.5, 0, 1) * 0.9
    return layer(np.clip(a, 0, 1))

def curl():
    """The curled tip on the head, Zipplop's signature. Root at (60, 140) in a 160 px picture."""
    pts = []
    for i in range(90):
        t = i / 89
        x = (1 - t) ** 3 * 60 + 3 * (1 - t) ** 2 * t * 40 + 3 * (1 - t) * t * t * 78 + t ** 3 * 124
        y = (1 - t) ** 3 * 140 + 3 * (1 - t) ** 2 * t * 52 + 3 * (1 - t) * t * t * 4 + t ** 3 * 56
        pts.append((x, y, 27 * (1 - t) ** 1.2 + 11.5 * min(1, t * 1.6)))
    def stamp(grow, dx=0, dy=0, scale=1.0, first=0, last=90):
        img, d = canvas(160, 160)
        for x, y, r in pts[first:last]:
            ellipse(d, x + dx * r, y + dy * r, r * scale + grow, r * scale + grow, (255, 255, 255, 255))
        return np.asarray(down(img).getchannel("A"), np.float32) / 255
    fill = stamp(0)
    x, y = grid(160, 160)
    def picture(alpha, value=255):
        value = np.ones((160, 160)) * value
        return from_array(np.dstack([value, value, value]), alpha)
    soft = lambda a, r: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255
    yield "curl_outline", picture(np.clip(stamp(6) - stamp(-2), 0, 1))
    yield "curl_base", picture(fill, 232 + 23 * smooth(150, 20, y))
    lit = soft(stamp(0, 0.30, -0.30, 0.62), 3)
    yield "curl_shade", picture(np.clip(1 - lit * 1.5, 0, 1) * 0.55 * fill)
    yield "curl_gloss", picture(soft(stamp(0, 0.42, -0.42, 0.20, 22, 74), 0.8) * fill * 0.92)

# ---------------------------------------------------------------- face

def eye_white():
    x, y = grid(96, 120)
    u, v = (x - 48) / 43, (y - 60) / 55
    r = np.hypot(u, v)
    top = smooth(0.1, -1.0, v)[..., None]  # soft shadow under the lid
    color = np.array(WHITE) * (1 - top) + np.array((196, 205, 236)) * top
    img = from_array(color, np.clip((1 - r) * 45, 0, 1))
    ring = np.clip((1.085 - r) * 45, 0, 1) * np.clip((r - 0.965) * 45, 0, 1)
    img.alpha_composite(flat((52, 30, 66), ring * 0.8))
    return img

def iris():
    """Grey, tinted with a deep shade of the skin: each skin has its own eye colour."""
    x, y = grid(72, 84)
    u, v = (x - 36) / 33, (y - 42) / 39
    r = np.hypot(u, v)
    value = 70 + 185 * smooth(-0.1, 0.95, v) * smooth(1.0, 0.55, r) + 25 * smooth(0.8, 0.2, r)
    value = np.clip(value - 60 * smooth(0.78, 1.0, r), 0, 255)
    return from_array(np.dstack([value] * 3), np.clip((1 - r) * 34, 0, 1))

def pupil():
    img, d = canvas(40, 48)
    ellipse(d, 20, 24, 18, 22, (20, 10, 34, 255))
    return down(img)

def catchlight():
    img, d = canvas(64, 72)
    ellipse(d, 41, 21, 13, 15, (255, 255, 255, 255))
    ellipse(d, 20, 52, 6, 6.5, (255, 255, 255, 235))
    ellipse(d, 31, 61, 2.6, 2.6, (255, 255, 255, 190))
    return down(img)

def stroke(w, h, paths, width, color=INK):
    img, d = canvas(w, h)
    for pts in paths:
        line(d, pts, color, width)
        for x, y in pts: ellipse(d, x, y, width / 2, width / 2, color)
    return down(img)

def arc(cx, cy, rx, ry, a0, a1, n=18):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

def eyes():
    yield "eye_happy", stroke(96, 120, [arc(48, 78, 30, 34, 200, 340)], 12)
    yield "eye_shut", stroke(96, 120, [arc(48, 40, 31, 26, 25, 155)], 11)
    yield "eye_ouch", stroke(96, 120, [[(22, 36), (70, 60), (22, 84)]], 12)
    spiral = [(48 + (4 + 29 * i / 60) * math.cos(i / 60 * 4.4 * math.pi),
               60 + (4 + 29 * i / 60) * math.sin(i / 60 * 4.4 * math.pi)) for i in range(61)]
    yield "eye_dizzy", stroke(96, 120, [spiral], 8.5)
    yield "brow", stroke(80, 32, [arc(40, 40, 36, 24, 236, 304)], 10)

def mouth_open_shape(name, outline, tongue_y, teeth):
    w, h = 112, 88
    mask_img, md = canvas(w, h)
    poly(md, outline, (255, 255, 255, 255))
    mask = np.asarray(down(mask_img).getchannel("A"), np.float32) / 255
    img, d = canvas(w, h)
    d.rectangle(S(0, 0, w, h), fill=(78, 20, 44, 255))
    ellipse(d, 56, tongue_y, 27, 17, (255, 112, 140, 255))
    ellipse(d, 49, tongue_y - 6, 9, 4.5, (255, 168, 186, 255))
    if teeth: d.rounded_rectangle(S(26, 8, 86, teeth), 6 * SS, fill=(255, 255, 255, 255))
    inner = down(img)
    a = np.asarray(inner, np.float32).copy()
    a[..., 3] = mask * 255
    out = Image.fromarray(a.astype(np.uint8), "RGBA")
    out.alpha_composite(stroke(w, h, [outline + outline[:2]], 6.5))
    return name, out

def mouths():
    yield "mouth_smile", stroke(112, 88, [arc(56, 20, 30, 27, 32, 148)], 9.5)
    yield mouth_open_shape("mouth_grin", [(20, 22), (56, 26), (92, 22)] + arc(56, 24, 36, 45, 6, 174), 64, 32)
    yield mouth_open_shape("mouth_o", arc(56, 44, 22, 29, 0, 350, 35), 70, 0)
    yield mouth_open_shape("mouth_yell", [(26, 30), (56, 18), (86, 30)] + arc(56, 42, 32, 36, 10, 170), 74, 34)
    img, d = canvas(112, 88)
    d.rounded_rectangle(S(24, 28, 88, 56), 13 * SS, fill=(255, 255, 255, 255), outline=INK, width=7 * SS)
    line(d, [(27, 42), (85, 42)], INK, 3.5)
    for x in (43, 56, 69): line(d, [(x, 31), (x, 53)], INK, 2.6)
    yield "mouth_grit", down(img)
    yield "mouth_wavy", stroke(112, 88, [[(24 + i * 2.0, 44 + 7 * math.sin(i / 32 * 3 * math.pi)) for i in range(33)]], 8)
    yield "mouth_smirk", stroke(112, 88, [[(30, 40), (44, 48), (60, 49), (74, 42), (84, 30)]], 9.5)

def cheek():
    x, y = grid(64, 40)
    a = np.exp(-(((x - 32) / 21) ** 2 + ((y - 20) / 12.5) ** 2) ** 1.4)
    return flat(WHITE, a)

# ---------------------------------------------------------------- reaction effects

def shadow():
    x, y = grid(128, 48)
    r = np.hypot((x - 64) / 60, (y - 24) / 21)
    return flat(WHITE, np.clip(1 - r, 0, 1) ** 1.25)

def dot():
    img, d = canvas(16, 16)
    d.rectangle(S(0, 0, 16, 16), fill=(255, 255, 255, 255))
    return down(img)

def flame():
    def tongue(w, h, k):
        cx = 40
        pts = [(cx + 3 * k, 96 - 88 * h), (cx + 17 * w, 96 - 52 * h)] + arc(cx, 96 - 30 * h, 27 * w, 27 * h, -10, 190) + [(cx - 17 * w, 96 - 52 * h)]
        img, d = canvas(80, 104)
        poly(d, pts, (255, 255, 255, 255))
        return np.asarray(down(img).getchannel("A"), np.float32) / 255
    img = flat((255, 96, 20), tongue(1, 1, 1))
    img.alpha_composite(flat((255, 176, 32), tongue(0.72, 0.72, -1)))
    img.alpha_composite(flat((255, 242, 150), tongue(0.42, 0.44, 0.4)))
    return img

def frost():
    """A little crown of ice crystals that settles on the head."""
    img, d = canvas(160, 80)
    for x, base, h, w, lean in ((34, 66, 34, 11, -12), (58, 58, 48, 13, -5), (84, 56, 60, 15, 1), (110, 59, 44, 12, 7), (132, 68, 30, 10, 13)):
        tip = (x + lean, base - h)
        poly(d, [(x - w, base), (x - w * 0.55 + lean * 0.7, base - h * 0.7), tip, (x, base + 8)], (236, 252, 255, 255))
        poly(d, [(x, base + 8), tip, (x + w * 0.55 + lean * 0.7, base - h * 0.7), (x + w, base)], (132, 208, 245, 255))
        line(d, [(x - w, base), (x - w * 0.55 + lean * 0.7, base - h * 0.7), tip,
                 (x + w * 0.55 + lean * 0.7, base - h * 0.7), (x + w, base)], (66, 130, 196, 255), 2.5)
    for x in range(30, 141, 14):
        ellipse(d, x, 66 - 8 * math.sin((x - 30) / 110 * math.pi), 11, 6.5, (236, 250, 255, 255))
    return down(img)

def bubble():
    x, y = grid(256, 256)
    u, v = (x - 128) / 124, (y - 128) / 124
    r = np.hypot(u, v)
    a = smooth(0.62, 0.98, r) * 0.55 * np.clip((1 - r) * 60, 0, 1)
    a += np.clip(1 - np.abs(r - 0.975) / 0.02, 0, 1) * 0.85
    a += np.exp(-(((np.hypot(u, v) - 0.82) / 0.05) ** 2)) * smooth(0.2, 0.75, u * 0.7 - v * 0.7) * 0.9
    return flat(WHITE, np.clip(a, 0, 1))

def drop():
    img, d = canvas(48, 64)
    poly(d, [(24, 4)] + arc(24, 42, 17, 18, -22, 202), (58, 130, 200, 255))
    poly(d, [(24, 12)] + arc(24, 42, 13, 14, -22, 202), (160, 224, 255, 255))
    ellipse(d, 30, 40, 3.5, 6, (255, 255, 255, 255))
    return down(img)

# ---------------------------------------------------------------- hats

OUTLINE = (40, 20, 40, 255)

def shaded(w, h, parts, light=0.30, dark=0.34):
    """Parts are (draw function, colour). Each gets a soft top-right light and a dark edge."""
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    x, y = grid(w, h)
    for paint, color in parts:
        img, d = canvas(w, h)
        paint(d)
        mask = np.asarray(down(img).getchannel("A"), np.float32) / 255
        if mask.max() == 0: continue
        ys, xs = np.nonzero(mask > 0.5)
        u = (x - xs.min()) / max(1, xs.max() - xs.min())
        v = (y - ys.min()) / max(1, ys.max() - ys.min())
        t = np.clip((u - 0.5) * 0.7 - (v - 0.5) * 1.1, -1, 1)[..., None]
        base = np.array(color, np.float32)
        col = np.where(t > 0, base + (255 - base) * t * light * 2, base * (1 + t * dark * 1.4))
        m = Image.fromarray((mask * 255).astype(np.uint8))
        grown = np.asarray(m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
        out.alpha_composite(flat(OUTLINE[:3], grown))
        out.alpha_composite(from_array(col, mask))
    return out

def gloss_on(img, paths, width, alpha=170):
    over = stroke(img.width, img.height, paths, width, (255, 255, 255, alpha))
    img.alpha_composite(over.filter(ImageFilter.GaussianBlur(1.0)))
    return img

def hat_cap():
    """Brim line at y=108; the crown is centred on x=104."""
    dome = lambda d: poly(d, arc(104, 108, 66, 76, 180, 360, 30), (255,) * 4)
    brim = lambda d: poly(d, [(122, 92), (170, 90), (212, 100), (222, 112), (206, 119), (150, 116), (116, 112)], (255,) * 4)
    band = lambda d: d.rounded_rectangle(S(36, 100, 172, 116), 8 * SS, fill=(255,) * 4)
    knob = lambda d: ellipse(d, 104, 33, 11, 8, (255,) * 4)
    patch = lambda d: ellipse(d, 120, 72, 17, 17, (255,) * 4)
    drop = lambda d: (poly(d, [(120, 59), (129, 75), (111, 75)], (255,) * 4), ellipse(d, 120, 77, 9.5, 8.5, (255,) * 4))
    img = shaded(256, 144, [(dome, (228, 52, 58)), (knob, (170, 30, 48)), (band, (172, 30, 50)), (brim, (206, 40, 54)),
                            (patch, (250, 244, 236)), (drop, (60, 150, 235))])
    img.alpha_composite(stroke(256, 144, [arc(104, 108, 34, 72, 244, 190)], 2.4, (120, 16, 40, 150)))
    return gloss_on(img, [arc(104, 108, 52, 61, 282, 322)], 8)

def hat_glasses():
    """Lens centres at (68, 60) and (188, 60), 120 px apart, like the eyes."""
    img, d = canvas(256, 120)
    for cx in (68, 188):
        box = S(cx - 52, 14, cx + 52, 106)
        d.rounded_rectangle(box, 40 * SS, fill=(120, 190, 255, 62))
        d.rounded_rectangle(box, 40 * SS, outline=OUTLINE, width=15 * SS)
        d.rounded_rectangle(S(cx - 49, 17, cx + 49, 103), 37 * SS, outline=(58, 46, 80, 255), width=8 * SS)
    line(d, [(116, 52), (128, 45), (140, 52)], OUTLINE, 11)
    for x0, x1 in ((18, 3), (238, 253)): line(d, [(x0, 48), (x1, 40)], OUTLINE, 10)
    img = down(img)
    for cx in (68, 188):
        gloss_on(img, [[(cx + 6, 30), (cx + 28, 34), (cx + 36, 48)]], 7, 210)
        gloss_on(img, [[(cx - 34, 78), (cx - 24, 90)]], 5, 120)
    return img

def hat_bow():
    """Knot at (100, 70)."""
    def wing(side):
        pts = [(100, 68), (100 + side * 34, 32), (100 + side * 70, 22), (100 + side * 84, 46),
               (100 + side * 82, 94), (100 + side * 64, 112), (100 + side * 32, 100)]
        return lambda d: poly(d, pts, (255,) * 4)
    def tail(side):
        return lambda d: poly(d, [(100, 74), (100 + side * 40, 128), (100 + side * 26, 122), (100 + side * 14, 134), (100 - side * 6, 82)], (255,) * 4)
    knot = lambda d: d.rounded_rectangle(S(78, 46, 122, 94), 19 * SS, fill=(255,) * 4)
    img = shaded(200, 144, [(tail(-1), (190, 20, 86)), (tail(1), (190, 20, 86)), (wing(-1), (234, 40, 110)),
                            (wing(1), (234, 40, 110)), (knot, (250, 66, 132))])
    img.alpha_composite(stroke(200, 144, [[(78, 62), (52, 52)], [(78, 80), (50, 90)], [(122, 62), (148, 52)], [(122, 80), (150, 90)]], 4, (130, 8, 60, 170)))
    return gloss_on(img, [[(126, 42), (150, 36), (166, 40)], [(36, 44), (50, 35)], [(90, 56), (102, 53)]], 7)

def hat_crown():
    """Base line at y=132, centred on x=112."""
    body_ = lambda d: poly(d, [(36, 126), (26, 46), (68, 82), (112, 20), (156, 82), (198, 46), (188, 126)], (255,) * 4)
    tips = lambda d: [ellipse(d, x, y, 11, 11, (255,) * 4) for x, y in ((26, 42), (112, 17), (198, 42))]
    band = lambda d: d.rounded_rectangle(S(32, 104, 192, 134), 10 * SS, fill=(255,) * 4)
    gem = lambda cx, rx, ry: (lambda d: ellipse(d, cx, 119, rx, ry, (255,) * 4))
    heart = lambda d: poly(d, [(112, 58), (126, 80), (112, 98), (98, 80)], (255,) * 4)
    img = shaded(224, 144, [(body_, (255, 200, 40)), (tips, (255, 222, 80)), (band, (238, 162, 22)),
                            (heart, (232, 44, 84)), (gem(112, 13, 10), (232, 44, 84)),
                            (gem(68, 9, 8), (52, 170, 240)), (gem(156, 9, 8), (52, 170, 240))])
    return gloss_on(img, [[(44, 70), (48, 96)], [(112, 36), (99, 57)], [(160, 110), (180, 110)], [(116, 66), (122, 76)]], 6, 200)

def regions():
    yield from body()
    yield "body_bubbles", bubbles()
    yield from curl()
    for f in (eye_white, iris, pupil, catchlight, cheek, shadow, dot, flame, frost, bubble, drop,
              hat_cap, hat_glasses, hat_bow, hat_crown):
        yield f.__name__, f()
    yield from eyes()
    yield from mouths()

def build(out):
    pack(list(regions()), out, "mascot", 2048, 1024)

if __name__ == "__main__":
    build("app/src/main/assets/")

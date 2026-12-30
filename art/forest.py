"""The ancient sunlit forest: background layers, platforms and props."""
import math, random
from mathutils import Vector, Matrix
from common import *

L = 10.0  # a layer is 10 units wide (1000 game units) and repeats sideways
LAYER_PX = 1536


def wrap(fn, x, *args):
    """Draws something three times so the layer tiles without a seam."""
    state = args[0].getstate()
    for dx in (-L, 0, L):
        args[0].setstate(state)
        fn(x + dx, *args)


class Kit:
    """Meshes shared by many instances."""

    def __init__(self, rng):
        self.bark = material("bark", ["3a2618", "6b4a2e", "8a6a45"], scale=5, bump=1.0, bump_scale=14)
        self.leaf = [material(f"leaf{i}", c, scale=1.3, roughness=0.55, object_random=0.35) for i, c in enumerate((
            ["1f4a1c", "3f7a24", "7fae30"], ["2c5a18", "5d9426", "b7cf45"], ["123d26", "246b3a", "4f9a4a"]))]
        self.clusters = [cluster(f"c{i}", self.leaf[i % 3], random.Random(i), 90, 0.42, 0.17, 0.09) for i in range(6)]
        self.fern_mat = material("fern", ["2d6b22", "5aa02c", "a6cc48"], scale=2, roughness=0.6, object_random=0.3)
        self.vine = material("vine", ["2a4318", "4c6b24"], scale=6)
        self.stone = mossy("stone", ["4d4a42", "7d766a", "a59c8a"], ["2f5a14", "8ab52a"], 0.6)
        self.blade = [material(f"blade{i}", c, scale=3, roughness=0.6, object_random=0.4) for i, c in enumerate((
            ["3c7a1e", "78b52c"], ["5a9a22", "c2dc4a"]))]
        self.tufts = [self._tuft(f"tuft{i}", self.blade[i % 2], random.Random(20 + i)) for i in range(4)]
        self.petals = [material(f"petal{i}", [c], roughness=0.5) for i, c in enumerate(("ffffff", "ffcf2e", "ff6f9c", "b58cff"))]
        self.flowers = [self._flower(f"fl{i}", p) for i, p in enumerate(self.petals)]
        self.fern = [self._fern(f"fern{i}", random.Random(40 + i)) for i in range(3)]
        self.cap = material("cap", ["8f1c10", "c9361c", "e8642c"], scale=3, roughness=0.4, coat=0.4)
        self.gill = material("gill", ["e8d5ad", "fff0cf"], scale=9)
        self.dot_mesh = boulder("spot", self.gill, 3, 2, (1, 1, 0.45), 0.05, 0, True)
        self.ivy = [cluster(f"ivy{i}", self.leaf[1 if i else 0], random.Random(60 + i), 22, 0.11, 0.075, 0.06, 0.5) for i in range(2)]

    def _tuft(self, name, mat, rng):
        verts, faces = [], []
        for _ in range(16):
            h = rng.uniform(0.07, 0.17)
            a = rng.uniform(0, 6.28)
            bend = rng.uniform(0.01, 0.07)
            base = Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0))
            side = Vector((-math.sin(a), math.cos(a), 0)) * 0.008
            out = Vector((math.cos(a), math.sin(a), 0)) * bend
            mid = base + out * 0.35 + Vector((0, 0, h * 0.65))
            tip = base + out + Vector((0, 0, h))
            n = len(verts)
            verts += [base - side, base + side, mid + side * 0.7, mid - side * 0.7, tip]
            faces += [(n, n + 1, n + 2, n + 3), (n + 3, n + 2, n + 4)]
        return mesh(name, verts, faces, mat)

    def _flower(self, name, petal):
        v, f = leaf_shape(0.035, 0.026, 0.1)
        ms = [Matrix.Rotation(i * 2 * math.pi / 6, 4, "Z") @ Matrix.Rotation(-0.35, 4, "Y") for i in range(6)]
        me = scatter_mesh(name, v, f, ms, petal)
        yellow = material(name + "y", ["f2a40c"])
        me.materials.append(yellow)
        sv, sf = icosphere(1)
        base_v = [p.co.copy() for p in me.vertices]
        base_f = [tuple(p.vertices) for p in me.polygons]
        n = len(base_v)
        all_f = base_f + [tuple(n + i for i in face) for face in sf]
        out = mesh(name, base_v + [p * 0.012 for p in sv], all_f, petal)
        out.materials.append(yellow)
        for poly in out.polygons[len(base_f):]:
            poly.material_index = 1
        return out

    def _fern(self, name, rng):
        verts, faces = [], []
        lv, lf = leaf_shape(1, 0.3, 0.2)
        for frond in range(9):
            a = frond / 9 * 6.28 + rng.uniform(-0.3, 0.3)
            length = rng.uniform(0.6, 1.0)
            rise = rng.uniform(0.45, 0.85)
            d = Vector((math.cos(a), math.sin(a), 0))
            path = bezier((0, 0, 0), d * length * 0.2 + Vector((0, 0, rise)), d * length * 0.7 + Vector((0, 0, rise)), d * length + Vector((0, 0, rise * 0.35)), 16)
            for i in range(1, 16):
                p = path[i]
                t = (path[i + 1] - path[i - 1]).normalized()
                side = t.cross(Vector((0, 0, 1))).normalized()
                size = 0.2 * length * math.sin(math.pi * (i / 17) ** 0.8) + 0.02
                for s in (1, -1):
                    x = (side * s + t * 0.45).normalized()
                    z = x.cross(t * s).normalized()
                    y = z.cross(x)
                    m = Matrix((x, y, z)).transposed().to_4x4()
                    m.translation = p
                    base = len(verts)
                    verts += [m @ (Vector(v) * size) for v in lv]
                    faces += [tuple(base + k for k in f) for f in lf]
        return mesh(name, verts, faces, self.fern_mat)


# ---------------------------------------------------------------- plants

def crown(kit, rng, center, radius, count, flat=0.7, size=1.0):
    for _ in range(count):
        while True:
            p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            if p.length <= 1:
                break
        add(rng.choice(kit.clusters), Vector(center) + Vector((p.x * radius, p.y * radius * 0.6, p.z * radius * flat)),
            (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 6.28)), rng.uniform(0.75, 1.25) * size)


def vine(kit, rng, top, length):
    x, y, z = top
    path = [(x, y, z)]
    for i in range(1, 14):
        x += rng.uniform(-0.035, 0.035)
        path.append((x, y, z - length * i / 13))
    tube(path, [0.014] * len(path), 5, kit.vine)
    for p in path[2:]:
        for _ in range(2):
            add(rng.choice(kit.ivy), (p[0] + rng.uniform(-0.06, 0.06), p[1] - 0.03, p[2] + rng.uniform(-0.1, 0.1)),
                (rng.uniform(-0.6, 0.6), rng.uniform(0.3, 1.2), rng.uniform(0, 6.28)), rng.uniform(0.5, 0.95))


def giant_tree(x, rng, kit, y, height, radius, ground):
    """An old tree: twisted trunk, buttress roots, limbs, crown and hanging vines."""
    lean = rng.uniform(-0.5, 0.5)
    trunk = bezier((x, y, ground - 0.3), (x + rng.uniform(-0.5, 0.5), y, ground + height * 0.35),
                   (x + lean + rng.uniform(-0.4, 0.4), y, ground + height * 0.65), (x + lean, y, ground + height), 26)
    radii = [radius * (1.0 - 0.45 * (i / 26)) + radius * 0.9 * max(0, 1 - i / 4) ** 2 for i in range(27)]
    tube(trunk, radii, 22, kit.bark, rough=0.28, seed=rng.random() * 50)
    for k in range(6):  # roots
        a = k / 6 * 6.28 + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), math.sin(a) * 0.6, 0))
        base = Vector((x, y, ground))
        tube(bezier(base + Vector((0, 0, radius * 2.2)), base + d * radius * 1.2 + Vector((0, 0, radius * 0.7)),
                    base + d * radius * 2.4 + Vector((0, 0, 0.05)), base + d * radius * rng.uniform(2.8, 4.2) + Vector((0, 0, -0.25)), 12),
             [radius * 0.5 * (1 - i / 13) + 0.02 for i in range(13)], 10, kit.bark, rough=0.3, seed=k)
    for i in range(30):  # bark ridges
        a = rng.uniform(math.pi, 2 * math.pi)
        lo = rng.randint(0, 16)
        path = [trunk[j] + Vector((math.cos(a + j * 0.04) * radii[j], math.sin(a + j * 0.04) * radii[j], 0)) for j in range(lo, lo + 10)]
        tube(path, [0.008 + radius * 0.1 * math.sin(math.pi * j / 9) for j in range(10)], 6, kit.bark, rough=0.4, seed=i)
    for k in range(5):  # limbs
        i = 13 + k * 3
        side = -1 if k % 2 else 1
        start = trunk[min(i, 26)]
        end = start + Vector((side * rng.uniform(0.9, 1.9), rng.uniform(-0.3, 0.3), rng.uniform(0.5, 1.3)))
        limb = bezier(start, start + Vector((side * 0.5, 0, 0.1)), end - Vector((side * 0.2, 0, 0.5)), end, 10)
        tube(limb, [radius * 0.4 * (1 - j / 14) for j in range(11)], 10, kit.bark, rough=0.2, seed=k)
        crown(kit, rng, end + Vector((0, 0, 0.25)), 0.85, 34)
        if rng.random() < 0.8:
            vine(kit, rng, limb[6], rng.uniform(0.8, 2.6))
    crown(kit, rng, trunk[-1] + Vector((0, 0, 0.3)), 1.6, 90)


def ground_strip(kit, rng, y, z, depth, amp, grass=600, flowers=60):
    """Rolling mossy ground that repeats every L units, covered in grass."""
    nx, ny = 180, 18
    k = [(rng.randint(1, 3), rng.random() * 6.28), (rng.randint(4, 7), rng.random() * 6.28)]

    def height(x, v):
        return z + amp * (math.sin(2 * math.pi * k[0][0] * x / L + k[0][1]) + 0.4 * math.sin(2 * math.pi * k[1][0] * x / L + k[1][1])) + v * 0.25

    verts, faces = [], []
    for j in range(ny + 1):
        v = j / ny
        for i in range(nx * 3 + 1):
            x = -1.5 * L + i * L / nx
            front = -0.9 if j == 0 else 0
            verts.append((x, y - depth / 2 + v * depth, height(x, v) + front))
    w = nx * 3 + 1
    for j in range(ny):
        for i in range(nx * 3):
            a = j * w + i
            faces.append((a, a + 1, a + w + 1, a + w))
    soil = mossy("soil", ["33261a", "55412a"], ["2c5212", "79a826"], 1.0)
    add(mesh("ground", verts, faces, soil))
    for n in range(grass + flowers):
        x, v = rng.random() * L, rng.random() ** 1.4
        pos = (y - depth / 2 + v * depth)
        for dx in (-L, 0, L):
            r = random.Random(n)
            if n < grass:
                add(r.choice(kit.tufts), (x + dx, pos, height(x, v)), (0, 0, r.uniform(0, 6.28)), r.uniform(0.8, 1.7))
            else:
                add(r.choice(kit.flowers), (x + dx, pos, height(x, v) + r.uniform(0.07, 0.15)), (r.uniform(0.3, 0.9), 0, r.uniform(-0.5, 0.5)), r.uniform(1.0, 1.7))
    return height


def mushroom(x, rng, kit, y, z, size):
    lean = rng.uniform(-0.12, 0.12) * size
    tube(bezier((x, y, z), (x, y, z + size * 0.3), (x + lean, y, z + size * 0.6), (x + lean, y, z + size * 0.8), 10),
         [size * (0.16 - 0.006 * i) for i in range(11)], 14, kit.gill, rough=0.08)
    v, f = icosphere(5)
    top = [Vector((p.x, p.y, max(p.z, -0.05 - 0.12 * (p.x ** 2 + p.y ** 2)) * 0.68)) * size * 0.55 for p in v]
    center = Vector((x + lean, y, z + size * 0.78))
    add(mesh("cap", top, f, kit.cap), center)
    for _ in range(16):
        a, t = rng.uniform(0, 6.28), rng.uniform(0.15, 0.85)
        p = Vector((math.cos(a) * t, math.sin(a) * t, math.sqrt(1 - t * t) * 0.68)) * size * 0.55
        add(kit.dot_mesh, center + p, (0, 0, a), size * rng.uniform(0.025, 0.055))


def bush(x, rng, kit, y, z, size):
    crown(kit, rng, (x, y, z), size, int(14 * size / 0.5), 0.6, 0.62)
    for _ in range(int(14 * size)):
        add(rng.choice(kit.flowers), (x + rng.uniform(-size, size), y - size * 0.6, z + rng.uniform(-size * 0.3, size * 0.55)),
            (rng.uniform(0.9, 1.5), 0, rng.uniform(-0.6, 0.6)), rng.uniform(1.2, 1.9))


# ---------------------------------------------------------------- layers

def setup_layer(samples=40, strength=0.85):
    reset(samples)
    world("a9cfff", strength)
    sun("ffe6b0", 5.0)
    camera(LAYER_PX, LAYER_PX, L, (0, 0, L / 2), tilt=0)


def layer_far(out):
    """Misty cliffs with waterfalls and a canopy sea."""
    setup_layer()
    rng = random.Random(11)
    kit = Kit(rng)
    cliff = mossy("cliff", ["56655c", "84907c", "b3b39a"], ["2e6324", "76a840"], 0.75)
    water = material("water", ["cfeeff", "ffffff"], scale=14, roughness=0.25, emission="bfe6ff", strength=0.5)
    rocks = [boulder(f"cl{i}", cliff, i + 2, 6, (1, 0.8, 1), 0.45, 0.4) for i in range(3)]
    for x0, top, width in ((-3.3, 6.3, 1.5), (1.0, 5.3, 1.1), (3.9, 6.9, 1.3)):
        for dx in (-L, 0, L):
            r = random.Random(int(x0 * 10))
            x = x0 + dx
            z = 1.0
            while z < top:
                add(r.choice(rocks), (x + r.uniform(-0.3, 0.3), 6 + r.uniform(-0.2, 0.2), z),
                    (r.uniform(-0.15, 0.15), r.uniform(-0.15, 0.15), r.uniform(0, 6.28)), (width * r.uniform(0.75, 1.05), width * 0.8, r.uniform(0.7, 1.0)))
                z += 0.75
            crown(kit, r, (x, 5.6, top + 0.6), width * 0.8, 40, 0.5, 0.8)
            if width > 1.2:
                for s in range(7):
                    wx = x + (s - 3) * 0.055
                    path = [(wx + r.uniform(-0.02, 0.02), 6 - width * 0.95 - 0.05 * math.sin(i), top + 0.1 - i * (top - 1.6) / 20) for i in range(21)]
                    tube(path, [0.022 + 0.02 * i / 20 for i in range(21)], 6, water, rough=0.3, seed=s)
    for n in range(230):
        x, depth = rng.random() * L, rng.random()
        r2 = random.Random(n + 500)
        z = 0.5 + 2.2 * (1 - depth) ** 0.5 * 0 + depth * 1.6 + 0.55 * math.sin(2 * math.pi * 2 * x / L + 1) + r2.uniform(-0.3, 0.3)
        for dx in (-L, 0, L):
            r = random.Random(n)
            crown(kit, r, (x + dx, 2.5 + depth * 2.5, z), 0.55, 7, 0.75, 0.9)
    ground_strip(kit, rng, 2.0, 0.25, 1.5, 0.2, 0, 0)
    render(out)


def layer_mid(out):
    """Giant trees framing open gaps, with vines, ferns and flowers below."""
    setup_layer(48)
    rng = random.Random(23)
    kit = Kit(rng)
    h = ground_strip(kit, rng, 0.6, 1.55, 2.2, 0.18, 500, 50)
    for x, radius, height in ((-3.6, 0.46, 7.6), (0.9, 0.34, 7.0), (3.4, 0.2, 5.4)):
        wrap(lambda px, r, *a: giant_tree(px, r, kit, 1.0, height, radius, 1.6), x, random.Random(int(radius * 100)))
    for i in range(16):
        x = (i + rng.random() * 0.6) * L / 16 - L / 2
        wrap(lambda px, r: add(r.choice(kit.fern), (px, 0.2, h((px + L / 2) % L - 0, 0.3) - 0.02), (0, 0, r.uniform(0, 6.28)), r.uniform(0.45, 0.85)), x, random.Random(300 + i))
    for i in range(20):  # hanging canopy along the top edge
        x = (i + rng.random()) * L / 20 - L / 2
        def canopy(px, r):
            crown(kit, r, (px, 0.8, 9.55 + r.uniform(-0.2, 0.35)), 0.75, 22, 0.6)
            if r.random() < 0.45:
                vine(kit, r, (px, 0.5, 9.3), r.uniform(0.6, 2.0))
        wrap(canopy, x, random.Random(700 + i))
    render(out)


def layer_near(out):
    """Foreground undergrowth: ferns, mushrooms, flowering bushes and stones."""
    setup_layer(48)
    rng = random.Random(37)
    kit = Kit(rng)
    ground_strip(kit, rng, -0.3, 0.55, 1.7, 0.14, 900, 110)
    stones = [boulder(f"st{i}", kit.stone, i + 9, 5, (1, 0.8, 0.65), 0.35, 0.3, True) for i in range(3)]
    for i in range(9):
        x = (i + rng.uniform(0.1, 0.9)) * L / 9 - L / 2
        wrap(lambda px, r: add(r.choice(stones), (px, r.uniform(-0.2, 0.5), 0.65), (0, 0, r.uniform(0, 6.28)), r.uniform(0.18, 0.5)), x, random.Random(80 + i))
    for i, x in enumerate((-3.9, -1.2, 1.9, 4.1)):
        wrap(lambda px, r: bush(px, r, kit, 0.5, 0.95, r.uniform(0.45, 0.8)), x, random.Random(90 + i))
    for i in range(20):
        x = (i + rng.uniform(0, 1)) * L / 20 - L / 2
        wrap(lambda px, r: add(r.choice(kit.fern), (px, r.uniform(-0.5, 0.3), 0.55), (r.uniform(-0.2, 0.2), 0, r.uniform(0, 6.28)), r.uniform(0.5, 1.15)), x, random.Random(100 + i))
    for x, s in ((-2.7, 1.35), (-2.2, 0.75), (0.5, 0.6), (3.0, 1.0), (3.35, 0.6)):
        wrap(lambda px, r: mushroom(px, r, kit, -0.5, 0.5, s), x, random.Random(int(x * 100)))
    render(out)


# ---------------------------------------------------------------- platforms

def pillar(i, out):
    """A weathered rock column with moss, ivy and roots. 1 unit wide, 6 tall."""
    reset(64)
    world("a9cfff", 0.75)
    sun("ffe6b0", 4.6)
    camera(256, 1536, 1.0, (0, 0, -3.0))
    rng = random.Random(200 + i)
    kit = Kit(rng)
    stone = mossy(f"col{i}", ["4a3c30", "7c6750", "a98f6e"], ["2f5a14", "86b02c"], 0.5, 0.9)
    rocks = [boulder(f"r{k}", stone, i * 10 + k, 6, (1, 1, 1), 0.28, 0.38) for k in range(4)]
    z = -0.12
    side = 1
    while z > -6.4:
        h = rng.uniform(0.3, 0.52)
        cut = rng.uniform(-0.2, 0.2)
        parts = [(0.0, 0.43)] if rng.random() < 0.55 else [(-0.22 + cut * 0.5, 0.25 + cut * 0.4), (0.22 + cut * 0.5, 0.25 - cut * 0.4)]
        for x, w in parts:
            add(rng.choice(rocks), (x + side * 0.015, rng.uniform(-0.04, 0.04), z - h * 0.8),
                (rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(-0.4, 0.4)), (w, 0.34, h * 0.98))
        z -= h * 1.55
        side = -side
    add(boulder("core", stone, i + 77, 5, (0.33, 0.25, 3.4), 0.08, 0.05), (0, 0.15, -3.3))
    for k in range(2 + i % 3):
        vine(kit, random.Random(i * 31 + k), (rng.uniform(-0.38, 0.38), -0.44, -0.05), rng.uniform(0.6, 2.4))
    for k in range(3):
        x = rng.uniform(-0.35, 0.35)
        tube(bezier((x, -0.3, 0), (x + rng.uniform(-0.2, 0.2), -0.46, -0.3), (x, -0.4, -0.6), (x + rng.uniform(-0.3, 0.3), -0.34, -rng.uniform(0.8, 1.5)), 12),
             [0.028 * (1 - j / 14) for j in range(13)], 7, kit.bark, rough=0.3, seed=k)
    for _ in range(70):
        add(rng.choice(kit.tufts), (rng.uniform(-0.4, 0.4), -0.34 - rng.random() * 0.06, -rng.random() ** 2 * 3), (rng.uniform(0.2, 0.9), 0, rng.uniform(0, 6.28)), rng.uniform(0.6, 1.0))
    render(out)


def cap(out, snow=False):
    """The grassy top of a platform. The walking surface is at 80 px from the top of 512x192."""
    reset(96)
    world("bfdcff", 0.85)
    sun("ffe6b0", 4.6)
    camera(512, 192, 1.2, (0, 0, 0), tilt=12, shift_px=16)
    rng = random.Random(5)
    kit = Kit(rng)
    soil = mossy("capsoil", ["3b2a1a", "604529"], ["2f5a14", "7fae2a"], 0.9)
    add(boulder("slab", soil, 4, 6, (0.545, 0.34, 0.11), 0.1, 0.08, True), (0, 0, -0.11))
    for _ in range(330):
        x, y = rng.uniform(-0.53, 0.53), rng.uniform(-0.28, 0.28)
        if (x / 0.56) ** 2 + (y / 0.33) ** 2 > 1:
            continue
        add(rng.choice(kit.tufts), (x, y, -0.035), (0, 0, rng.uniform(0, 6.28)), rng.uniform(0.45, 0.8))
    for _ in range(90):  # grass spilling over the front edge
        x = rng.uniform(-0.54, 0.54)
        add(rng.choice(kit.tufts), (x, -0.31 * math.sqrt(max(0.1, 1 - (x / 0.57) ** 2)), -0.07), (rng.uniform(2.0, 2.7), 0, rng.uniform(-0.4, 0.4)), rng.uniform(0.7, 1.3))
    for _ in range(16):
        x = rng.uniform(-0.48, 0.48)
        add(rng.choice(kit.flowers), (x, rng.uniform(-0.3, -0.12) if abs(x) > 0.14 else 0.2, rng.uniform(0.02, 0.06)), (rng.uniform(0.6, 1.1), 0, rng.uniform(-0.4, 0.4)), rng.uniform(0.9, 1.4))
    render(out)


def barrier(out):
    """A palisade of logs tied with rope: 20 x 278 game units."""
    reset(64)
    world("a9cfff", 0.8)
    sun("ffe6b0", 4.6)
    camera(96, 1280, 0.21, (0, 0, 1.39))
    wood = material("wood", ["4a2a12", "8a5626", "b9813f"], scale=16, bump=1.0, bump_scale=40)
    rope = material("rope", ["9a7a42", "d4b673"], scale=40, bump=0.8, bump_scale=60)
    tube([(0, 0, z * 0.1) for z in range(0, 27)] + [(0, 0, 2.77)], [0.082] * 27 + [0.01], 24, wood, rough=0.14, seed=4)
    for z in (0.55, 1.45, 2.35):
        for k in range(5):
            tube([(math.cos(a / 24 * 6.28) * 0.092, math.sin(a / 24 * 6.28) * 0.092, z + k * 0.026 + 0.012 * math.sin(a / 24 * 6.28)) for a in range(25)], [0.014] * 25, 8, rope)
    render(out)


def all_forest(out):
    layer_far(f"{out}/raw_far.png")
    layer_mid(f"{out}/raw_mid.png")
    layer_near(f"{out}/raw_near.png")
    for i in range(4):
        pillar(i, f"{out}/forest_rock{i}.png")
    cap(f"{out}/forest_grass.png")
    barrier(f"{out}/wall.png")

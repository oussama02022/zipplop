"""The jelly, its faces, hats, the coin, the mushroom spring and the power orb."""
import math, random
from mathutils import Vector, Matrix
from common import *

COLORS = ["5ee04a", "4aa8ff", "a678ff", "ff6f8f", "ffc83d",  # skins
          "ffa500", "ff78b4", "00e5ff", "9fd4ff", "ff38e0"]  # fire rubber ice shield magnet
FRAME = 2.098  # the body (radius 1) fills the same part of the sprite as the old one


def studio(width, height, ortho, target=(0, 0, 0), tilt=0, samples=64):
    reset(samples)
    world("cfe4ff", 0.7)
    sun("fff2d6", 3.2, 45, 40, 12)
    sun("9fd0ff", 1.6, 70, -110, 20)  # cool rim light from the left
    camera(width, height, ortho, target, tilt)


def shape(p):
    """Soft drop: a bit flatter at the bottom, slightly narrower at the top."""
    z = p.z * (0.93 if p.z < 0 else 1.0)
    k = 1.0 + 0.05 * max(0, -p.z) - 0.04 * max(0, p.z)
    return Vector((p.x * k, p.y * k, z))


def body(color, out):
    studio(256, 256, FRAME)
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    deep = "%02x%02x%02x" % (int(r * 0.55), int(g * 0.55), int(b * 0.6))
    light = "%02x%02x%02x" % tuple(int(c + (255 - c) * 0.6) for c in (r, g, b))
    m = material("gel", [color], roughness=0.12, coat=1.0, sss=0.35)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    # colour: deep in the middle, bright towards the edge, like light through gel
    fres = n.new("ShaderNodeLayerWeight")
    fres.inputs["Blend"].default_value = 0.45
    ramp = n.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, lin(deep)
    cr.elements[1].position, cr.elements[1].color = 0.45, lin(color)
    cr.elements.new(0.9).color = lin(light)
    l.new(fres.outputs["Facing"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(geo.outputs["Position"], sep.inputs[0])
    glow = n.new("ShaderNodeMapRange")  # light gathering at the bottom
    glow.inputs["From Min"].default_value = -0.1
    glow.inputs["From Max"].default_value = -0.95
    glow.inputs["To Max"].default_value = 0.55
    l.new(sep.outputs["Z"], glow.inputs["Value"])
    p.inputs["Emission Color"].default_value = lin(light)
    l.new(glow.outputs["Result"], p.inputs["Emission Strength"])
    v, f = icosphere(6)
    add(mesh("body", [shape(q) for q in v], f, m))
    bubble = material("bubble", [light], roughness=0.1, emission=light, strength=0.8)
    sv, sf = icosphere(3)
    me = mesh("b", sv, sf, bubble)
    for x, z, s in ((0.55, -0.35, 0.075), (0.68, -0.1, 0.04), (0.38, -0.6, 0.035), (-0.62, -0.42, 0.045)):
        d = Vector((x, -math.sqrt(max(0, 1 - x * x - z * z)), z))
        add(me, shape(d), scale=(s, s * 0.35, s))
    shine = material("shine", ["ffffff"], emission="ffffff", strength=1.4)
    sm = mesh("s", sv, sf, shine)
    for x, z, sx, sz, rot in ((-0.45, 0.52, 0.2, 0.11, 0.6), (-0.66, 0.24, 0.06, 0.05, 0)):
        d = Vector((x, -math.sqrt(max(0, 1 - x * x - z * z)), z))
        add(sm, shape(d) * 1.0, (0, -rot, 0), (sx, 0.03, sz))
    render(out)


def face(kind, out):
    """Eyes and mouth alone, framed like the body so both line up."""
    studio(256, 256, FRAME, samples=48)
    white = material("white", ["fbfdff"], roughness=0.15, coat=1.0)
    black = material("black", ["0c0a14"], roughness=0.08, coat=1.0)
    iris = material("iris", ["2a3f6e", "3f5f99"], scale=20, roughness=0.1, coat=1.0)
    glint = material("glint", ["ffffff"], emission="ffffff", strength=2)
    tongue = material("tongue", ["e8506a"], roughness=0.4)
    sv, sf = icosphere(5)

    def ball(mat, pos, scale):
        add(mesh("m", sv, sf, mat), pos, scale=scale)

    def stroke(points, r):
        tube(points, [r * (0.6 + 0.4 * math.sin(math.pi * i / (len(points) - 1))) for i in range(len(points))], 10, black)

    for x in (-0.34, 0.38):
        z = 0.12
        if kind in ("open", "up"):
            dz = 0.09 if kind == "up" else 0.0
            ball(white, (x, -0.93, z), (0.27, 0.16, 0.31))
            ball(iris, (x + 0.05, -1.07, z - 0.01 + dz), (0.17, 0.07, 0.19))
            ball(black, (x + 0.06, -1.12, z - 0.01 + dz), (0.105, 0.05, 0.12))
            ball(glint, (x + 0.0, -1.19, z + 0.075 + dz), (0.052, 0.02, 0.058))
            ball(glint, (x + 0.11, -1.18, z - 0.07 + dz), (0.024, 0.01, 0.026))
            stroke(bezier((x - 0.22, -1.0, z + 0.4), (x - 0.08, -1.05, z + 0.47), (x + 0.08, -1.05, z + 0.47), (x + 0.2, -1.0, z + 0.41), 12), 0.032)
        elif kind == "closed":
            stroke(bezier((x - 0.22, -1.02, z), (x - 0.08, -1.06, z - 0.13), (x + 0.08, -1.06, z - 0.13), (x + 0.22, -1.02, z), 14), 0.042)
        else:  # dizzy
            for a in (0.75, -0.75):
                d = Vector((math.cos(a), 0, math.sin(a))) * 0.2
                stroke([Vector((x, -1.05, z)) - d, Vector((x, -1.07, z)), Vector((x, -1.05, z)) + d], 0.048)
    if kind in ("open", "closed"):
        stroke(bezier((-0.2, -1.0, -0.3), (-0.08, -1.05, -0.46), (0.14, -1.05, -0.46), (0.26, -1.0, -0.3), 16), 0.04)
    else:
        ball(black, (0.03, -0.96, -0.4), (0.13, 0.07, 0.16))
        ball(tongue, (0.03, -1.02, -0.48), (0.085, 0.04, 0.065))
    render(out)


def hats(out):
    """Four hats, each 256x192 like the old sprites."""
    gold = lambda: material("gold", ["f2a81c", "ffd65a"], scale=3, roughness=0.22, metallic=1.0)
    sv, sf = None, None
    # cap
    studio(256, 192, 2.3, (0.12, 0, 0.3), 14)
    red = material("red", ["b81d1d", "e8352c"], scale=30, roughness=0.6, bump=0.3, bump_scale=60)
    v, f = icosphere(5)
    add(mesh("dome", [Vector((p.x * 0.8, p.y * 0.8, max(p.z, 0) * 0.72)) for p in v], f, red))
    brim = [Vector((0.55 + p.x * 0.66, p.y * 0.62, p.z * 0.06 - 0.06 * max(0, p.x) ** 2)) for p in v]
    add(mesh("brim", brim, f, red), (0, -0.05, 0.02))
    add(mesh("button", [p * 0.1 for p in v], f, material("w", ["f4f4f4"])), (0, 0, 0.72))
    for a in (-1.2, -1.95):
        tube([(0.805 * math.cos(a) * math.cos(t / 12 * 1.55), 0.805 * math.sin(a) * math.cos(t / 12 * 1.55), 0.725 * math.sin(t / 12 * 1.55)) for t in range(13)], [0.012] * 13, 6, material("seam", ["ffb0a8"]))
    render(f"{out}/hat_cap.png")
    # crown
    studio(256, 192, 2.1, (0, 0, 0.42), 12)
    g = gold()
    n = 40
    verts, faces = [], []
    for i in range(n):
        a = i / n * 2 * math.pi
        spike = abs((i % 8) / 4 - 1)
        top = 0.45 + 0.6 * spike ** 1.6
        for r, z in ((0.78, 0.0), (0.84, top), (0.74, top), (0.7, 0.0)):
            verts.append((math.cos(a) * r, math.sin(a) * r, z))
    for i in range(n):
        j = (i + 1) % n
        for k in range(4):
            faces.append((i * 4 + k, j * 4 + k, j * 4 + (k + 1) % 4, i * 4 + (k + 1) % 4))
    add(mesh("crown", verts, faces, g, False))
    v, f = icosphere(4)
    for z in (0.02, 0.36):
        tube([(math.cos(a / 48 * 6.283) * 0.8, math.sin(a / 48 * 6.283) * 0.8, z) for a in range(49)], [0.055] * 49, 10, g)
    for i in range(5):
        a = i / 5 * 2 * math.pi - math.pi / 2
        add(mesh("tip", [p * 0.1 for p in v], f, g), (math.cos(a) * 0.79, math.sin(a) * 0.79, 1.08))
        gem = material(f"gem{i}", ["d8103c" if i == 0 else "1f6fe0"], roughness=0.04, coat=1.0, emission="d8103c" if i == 0 else "1f6fe0", strength=0.25)
        add(mesh("gem", [p * 0.13 for p in v], f, gem, False), (math.cos(a) * 0.84, math.sin(a) * 0.84, 0.19))
    render(f"{out}/hat_crown.png")
    # bow
    studio(256, 192, 2.2, (0, 0, 0), 0)
    silk = material("silk", ["d8226a", "ff5c9a"], scale=2, roughness=0.3, coat=0.6)
    v, f = icosphere(6)
    for s in (-1, 1):
        lobe = []
        for p in v:
            t = (p.x + 1) / 2
            fold = 1 + 0.16 * math.sin(math.atan2(p.z, p.y) * 5) * t
            lobe.append(Vector((s * t * 0.98, p.y * 0.24 * (0.35 + t) * fold, p.z * 0.62 * (0.22 + 0.78 * t ** 0.7) * fold)))
        add(mesh("lobe", lobe, f if s > 0 else [tuple(reversed(x)) for x in f], silk))
    add(mesh("knot", [Vector((p.x * 0.22, p.y * 0.3, p.z * 0.27)) for p in v], f, silk))
    render(f"{out}/hat_bow.png")
    # glasses
    studio(256, 192, 2.2, (0, 0, 0), 0)
    frame = material("frame", ["14121c"], roughness=0.15, coat=1.0)
    lens = material("lens", ["0a1430", "24407a"], scale=1.2, roughness=0.03, coat=1.0, metallic=0.6)
    v, f = icosphere(5)
    for x in (-0.52, 0.52):
        ring = [(x + math.copysign(abs(math.cos(a / 48 * 6.283)) ** 0.6, math.cos(a / 48 * 6.283)) * 0.42, -0.05,
                 math.copysign(abs(math.sin(a / 48 * 6.283)) ** 0.6, math.sin(a / 48 * 6.283)) * 0.32) for a in range(49)]
        tube(ring, [0.065] * 49, 10, frame)
        add(mesh("lens", [Vector((p.x * 0.4, p.y * 0.07, p.z * 0.3)) for p in v], f, lens), (x, 0, 0))
    tube(bezier((-0.12, -0.05, 0.1), (-0.05, -0.1, 0.2), (0.05, -0.1, 0.2), (0.12, -0.05, 0.1), 10), [0.05] * 11, 8, frame)
    render(f"{out}/hat_glasses.png")


def coin(out):
    """Eight frames of a spinning golden coin with a leaf."""
    for k in range(8):
        studio(128, 128, 2.15, samples=48)
        gold = material("gold", ["f0a014", "ffd24a"], scale=2, roughness=0.25, metallic=1.0, bump=0.15)
        rim = material("rim", ["ffc93c"], roughness=0.18, metallic=1.0)
        root = Matrix.Rotation(k / 8 * math.pi, 4, "Z")

        def put(me):
            add(me).matrix_world = root

        n = 48
        verts = [(math.cos(i / n * 6.283), y, math.sin(i / n * 6.283)) for y in (-0.13, 0.13) for i in range(n)]
        faces = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        faces += [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        put(mesh("disc", verts, faces, gold, False))
        v, f = leaf_shape(1.15, 0.62, 0.15)
        for y, sign in ((-0.16, 1), (0.16, -1)):
            torus = tube([(math.cos(a / 48 * 6.283) * 0.86, y, math.sin(a / 48 * 6.283) * 0.86) for a in range(49)], [0.09] * 49, 10, rim)
            torus.matrix_world = root
            m = Matrix.Rotation(math.radians(48), 4, "Y")
            put(scatter_mesh("leaf", v, f, [Matrix.Translation((-0.4, y * 1.15, -0.42)) @ Matrix.Rotation(math.radians(-45), 4, "Y") @ Matrix.Rotation(math.radians(90), 4, "X")], rim))
        render(f"{out}/coin{k}.png")


def spring(out):
    """A bouncy red mushroom, 56 x 26 game units."""
    studio(224, 104, 2.24, (0, 0, 0.42), 10, 64)
    capm = material("cap", ["b3200f", "e8452a", "ff7a3d"], scale=2.5, roughness=0.3, coat=0.7)
    pale = material("pale", ["ecd9b0", "fff2d2"], scale=8, roughness=0.6)
    v, f = icosphere(6)
    top = [Vector((p.x * 1.05, p.y * 0.75, max(p.z, -0.08) * 0.55)) for p in v]
    add(mesh("cap", top, f, capm), (0, 0, 0.3))
    add(mesh("stem", [Vector((p.x * 0.55, p.y * 0.45, p.z * 0.36)) for p in v], f, pale), (0, 0, 0.06))
    rng = random.Random(2)
    for _ in range(14):
        a, t = rng.uniform(0, 6.28), rng.uniform(0.1, 0.9)
        x, y = math.cos(a) * t, math.sin(a) * t
        s = rng.uniform(0.06, 0.13)
        add(mesh("dot", [Vector((p.x * s, p.y * s, p.z * s * 0.4)) for p in v], f, pale),
            (x * 1.05, y * 0.75, 0.3 + math.sqrt(1 - t * t) * 0.55))
    render(f"{out}/spring.png")


def orb(out):
    """A glass orb in neutral grey; the game tints it with the power's colour."""
    studio(128, 128, 2.1)
    glass = material("orb", ["9a9a9a", "ffffff"], scale=1.6, roughness=0.05, coat=1.0, emission="ffffff", strength=0.12)
    v, f = icosphere(5)
    add(mesh("o", v, f, glass))
    glint = material("g", ["ffffff"], emission="ffffff", strength=2.5)
    add(mesh("g", v, f, glint), (-0.42, -0.86, 0.44), (0, -0.7, 0), (0.24, 0.05, 0.13))
    ring = [(math.cos(a / 64 * 6.283) * 0.72, -0.72, math.sin(a / 64 * 6.283) * 0.72) for a in range(0, 24)]
    tube(ring, [0.035 * math.sin(math.pi * i / 23) + 0.004 for i in range(24)], 8, glint)
    render(f"{out}/orb.png")


def all_character(out):
    for c in COLORS:
        body(c, f"{out}/jelly_{c}.png")
    for kind in ("open", "up", "closed", "dizzy"):
        face(kind, f"{out}/face_{kind}.png")
    hats(out)
    coin(out)
    spring(out)
    orb(out)

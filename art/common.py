"""Shared helpers for the Blender (bpy) asset scripts."""
import math, random
import bpy
from mathutils import Vector, Matrix, noise

PREVIEW = False


def reset(samples=48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 12 if PREVIEW else samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 5
    s.cycles.transparent_max_bounces = 8
    s.render.film_transparent = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.view_settings.view_transform = "Standard"
    return s


def lin(hexcolor):
    """sRGB hex -> linear RGBA."""
    def f(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(hexcolor[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def world(color="bfdcff", strength=0.8):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = lin(color)
    bg.inputs["Strength"].default_value = strength


def sun(color="fff0d0", energy=4.0, rx=48, rz=38, angle=4):
    """Light from the upper right, slightly in front: the same for every asset."""
    d = bpy.data.lights.new("sun", "SUN")
    d.color = lin(color)[:3]
    d.energy = energy
    d.angle = math.radians(angle)
    o = bpy.data.objects.new("sun", d)
    o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
    bpy.context.collection.objects.link(o)


def camera(width_px, height_px, ortho_width, target, tilt=0.0, shift_px=0.0):
    """Orthographic camera looking along +Y, optionally tilted down by `tilt` degrees.
    shift_px moves the target point up in the image by that many pixels."""
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = width_px, height_px
    s.render.resolution_percentage = 50 if PREVIEW else 100
    c = bpy.data.cameras.new("cam")
    c.type = "ORTHO"
    big = max(width_px, height_px)
    c.ortho_scale = ortho_width * big / width_px
    c.shift_y = -shift_px / big
    c.clip_end = 1000
    o = bpy.data.objects.new("cam", c)
    t = math.radians(tilt)
    o.location = Vector(target) + Vector((0, -math.cos(t), math.sin(t))) * 60
    o.rotation_euler = (math.radians(90) - t, 0, 0)
    bpy.context.collection.objects.link(o)
    s.camera = o


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def material(name, colors, scale=4.0, roughness=0.8, bump=0.0, bump_scale=18.0, emission=None,
             strength=0.0, sss=0.0, coat=0.0, metallic=0.0, object_random=0.0):
    """Principled material whose colour varies by 3D noise between the given colours."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Coat Weight"].default_value = coat
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Scale"].default_value = 0.25
    coord = n.new("ShaderNodeNewGeometry")
    if len(colors) == 1:
        p.inputs["Base Color"].default_value = lin(colors[0])
    else:
        tex = n.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = 5
        l.new(coord.outputs["Position"], tex.inputs["Vector"])
        ramp = n.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        while len(cr.elements) < len(colors):
            cr.elements.new(0.5)
        for i, c in enumerate(colors):
            cr.elements[i].position = 0.34 + 0.32 * i / (len(colors) - 1)
            cr.elements[i].color = lin(c)
        value = tex.outputs["Fac"]
        if object_random:
            info = n.new("ShaderNodeObjectInfo")
            add = n.new("ShaderNodeMath")
            add.operation = "MULTIPLY_ADD"
            sub = n.new("ShaderNodeMath")
            sub.operation = "SUBTRACT"
            sub.inputs[1].default_value = 0.5
            l.new(info.outputs["Random"], sub.inputs[0])
            add.inputs[1].default_value = object_random
            l.new(sub.outputs[0], add.inputs[0])
            l.new(value, add.inputs[2])
            value = add.outputs[0]
        l.new(value, ramp.inputs["Fac"])
        l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    if bump:
        tex = n.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = bump_scale
        tex.inputs["Detail"].default_value = 8
        l.new(coord.outputs["Position"], tex.inputs["Vector"])
        b = n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.08
        l.new(tex.outputs["Fac"], b.inputs["Height"])
        l.new(b.outputs["Normal"], p.inputs["Normal"])
    if emission:
        p.inputs["Emission Color"].default_value = lin(emission)
        p.inputs["Emission Strength"].default_value = strength
    return m


def mesh(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    if mat:
        me.materials.append(mat)
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    me.update()
    return me


def add(me, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """Places a mesh; objects sharing a mesh are cheap instances."""
    o = bpy.data.objects.new(me.name, me)
    o.location = loc
    o.rotation_euler = rot
    o.scale = scale if hasattr(scale, "__len__") else (scale,) * 3
    bpy.context.collection.objects.link(o)
    return o


def tube(path, radii, sides=12, mat=None, rough=0.0, seed=0, name="tube"):
    """A tube along a path, with bark-like irregularity."""
    pts = [Vector(p) for p in path]
    verts, faces = [], []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = d.orthogonal().normalized() if i == 0 else (a - d * a.dot(d)).normalized()
        b = d.cross(a)
        for k in range(sides):
            ang = 2 * math.pi * k / sides
            off = a * math.cos(ang) + b * math.sin(ang)
            r = radii[i] * (1 + rough * noise.noise(Vector((k * 0.9, i * 0.35, seed))))
            verts.append(p + off * r)
    for i in range(len(pts) - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    faces.append(tuple(range(sides - 1, -1, -1)))
    faces.append(tuple(range((len(pts) - 1) * sides, len(pts) * sides)))
    me = mesh(name, verts, faces, mat)
    return add(me)


def bezier(p0, p1, p2, p3, n):
    p0, p1, p2, p3 = map(Vector, (p0, p1, p2, p3))
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3)
    return out


def leaf_shape(length, width, fold=0.25):
    """A pointed, slightly folded leaf along +X."""
    xs = [0.0, 0.2, 0.5, 0.8, 1.0]
    ws = [0.02, 0.8, 1.0, 0.6, 0.0]
    verts, faces = [], []
    for x, w in zip(xs, ws):
        z = math.sin(x * math.pi) * length * 0.12
        verts += [(x * length, w * width / 2, z + fold * w * width / 2), (x * length, 0, z), (x * length, -w * width / 2, z + fold * w * width / 2)]
    for i in range(len(xs) - 1):
        for k in range(2):
            a = i * 3 + k
            faces.append((a, a + 1, a + 4, a + 3))
    return verts, faces


def scatter_mesh(name, verts, faces, transforms, mat, smooth=True):
    """Merges many transformed copies of a small shape into one mesh."""
    out_v, out_f = [], []
    for m in transforms:
        base = len(out_v)
        out_v += [m @ Vector(v) for v in verts]
        out_f += [tuple(base + i for i in f) for f in faces]
    return mesh(name, out_v, out_f, mat, smooth)


def cluster(name, mat, rng, count, radius, length, width, flat=0.75):
    """A clump of leaves: the unit that tree crowns and bushes are made of."""
    v, f = leaf_shape(length, width)
    ms = []
    for _ in range(count):
        while True:
            p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            if p.length <= 1:
                break
        p = Vector((p.x * radius, p.y * radius, p.z * radius * flat))
        rot = Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.2, 0.9), 4, "Y") @ Matrix.Rotation(rng.uniform(-0.7, 0.7), 4, "X")
        ms.append(Matrix.Translation(p) @ rot @ Matrix.Scale(rng.uniform(0.7, 1.25), 4))
    return scatter_mesh(name, v, f, ms, mat)


def icosphere(subdiv):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1)
    bm.verts.ensure_lookup_table()
    v = [p.co.copy() for p in bm.verts]
    f = [tuple(x.index for x in face.verts) for face in bm.faces]
    bm.free()
    return v, f


def boulder(name, mat, seed, subdiv=5, size=(1, 1, 1), rough=0.35, facet=0.25, smooth=False):
    v, f = icosphere(subdiv)
    off = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
    out = []
    for p in v:
        n = noise.fractal(p * 1.3 + off, 0.9, 2.1, 5)
        cell = noise.voronoi(p * 2.2 + off)[0]
        r = 1 + rough * n * 0.6 + facet * (min(cell[1] - cell[0], 0.45) - 0.2)
        out.append(Vector((p.x * size[0], p.y * size[1], p.z * size[2])) * r)
    return mesh(name, out, f, mat, smooth)


def mossy(name, rock_colors, moss_colors, amount=0.55, bump=0.7):
    """Rock that grows moss on the surfaces facing up."""
    m = material(name, rock_colors, scale=2.5, roughness=0.9, bump=bump, bump_scale=9)
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    rock = p.inputs["Base Color"].links[0].from_socket
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(geo.outputs["True Normal"], sep.inputs[0])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 5
    nz.inputs["Detail"].default_value = 8
    l.new(geo.outputs["Position"], nz.inputs["Vector"])
    add_ = n.new("ShaderNodeMath")
    add_.operation = "MULTIPLY_ADD"
    add_.inputs[1].default_value = 2.4
    l.new(nz.outputs["Fac"], add_.inputs[0])
    l.new(sep.outputs["Z"], add_.inputs[2])
    step = n.new("ShaderNodeMapRange")
    step.inputs["From Min"].default_value = 2.0 - amount
    step.inputs["From Max"].default_value = 2.25 - amount
    l.new(add_.outputs[0], step.inputs["Value"])
    moss = n.new("ShaderNodeTexNoise")
    moss.inputs["Scale"].default_value = 24
    l.new(geo.outputs["Position"], moss.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.38
    ramp.color_ramp.elements[0].color = lin(moss_colors[0])
    ramp.color_ramp.elements[1].position = 0.64
    ramp.color_ramp.elements[1].color = lin(moss_colors[1])
    l.new(moss.outputs["Fac"], ramp.inputs["Fac"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    l.new(step.outputs["Result"], mix.inputs[0])
    l.new(rock, mix.inputs[6])
    l.new(ramp.outputs["Color"], mix.inputs[7])
    l.new(mix.outputs[2], p.inputs["Base Color"])
    return m

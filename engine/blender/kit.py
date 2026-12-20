"""Small modelling helpers shared by packs."""
import math

import bmesh
import bpy

_mats = {}


def rgb(hex_color):
    v = [int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v) + (1.0,)


def material(name, color, rough=0.55, emit=0.0, grain=0.0, scale=6.0, vary=0.0, metal=0.0):
    key = (name, color, rough, emit, grain, scale, vary, metal)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = rgb(color)
        b.inputs["Emission Strength"].default_value = emit
    if grain or vary:
        coord, tex = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value, tex.inputs["Detail"].default_value = scale, 6
        nt.links.new(coord.outputs["Object"], tex.inputs["Vector"])
        if grain:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = grain, 0.06
            nt.links.new(tex.outputs[0], bump.inputs["Height"])
            nt.links.new(bump.outputs[0], b.inputs["Normal"])
        if vary:
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            c = rgb(color)
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.7
            ramp.color_ramp.elements[0].color = tuple(x * (1 - vary) for x in c[:3]) + (1,)
            ramp.color_ramp.elements[1].color = tuple(min(1, x * (1 + vary)) for x in c[:3]) + (1,)
            nt.links.new(tex.outputs[0], ramp.inputs[0])
            nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    _mats[key] = m
    return m


def emission_input(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Strength"]


def _link(obj, parent, loc, rot):
    bpy.context.scene.collection.objects.link(obj)
    obj.parent, obj.location = parent, loc
    obj.rotation_euler = [math.radians(a) for a in rot]
    return obj


def empty(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    return _link(bpy.data.objects.new(name, None), parent, loc, rot)


def from_bmesh(name, bm, mats, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return _link(bpy.data.objects.new(name, me), parent, loc, rot)


def box(name, size, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.03, taper=1.0, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1
        v.co = (v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2])
    o = from_bmesh(name, bm, [mat], parent, loc, rot, smooth and bevel > 0)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.harden_normals = min(bevel, min(size) * 0.48), 4, True
    return o


def ball(name, size, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=0.5)
    for v in bm.verts:
        v.co = (v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])
    return from_bmesh(name, bm, [mat], parent, loc, rot)


def ring(name, radius, thick, depth, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=32):
    """A chunky ring whose hole faces -Y."""
    bm = bmesh.new()
    loops = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        loops.append([bm.verts.new((r * math.cos(a), y, r * math.sin(a))) for r, y in
                      ((radius, -depth / 2), (radius + thick, -depth / 2), (radius + thick, depth / 2), (radius, depth / 2))])
    for i in range(seg):
        a, b = loops[i], loops[(i + 1) % seg]
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = from_bmesh(name, bm, [mat], parent, loc, rot)
    mod = o.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments, mod.harden_normals = min(thick, depth) * 0.25, 3, True
    return o


def light(name, kind, color, energy, parent=None, loc=(0, 0, 0), size=0.2, target=None):
    d = bpy.data.lights.new(name, kind)
    d.color, d.energy = rgb(color)[:3], energy
    if kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    o = _link(bpy.data.objects.new(name, d), parent, loc, (0, 0, 0))
    if target is not None:
        from mathutils import Vector
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


# --- flat face shapes, drawn in the XZ plane facing -Y ---
def oval(w, h, power=2.0, n=36):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        pts.append((math.copysign(abs(c) ** (2 / power), c) * w / 2, math.copysign(abs(s) ** (2 / power), s) * h / 2))
    return pts


def clip(pts, z, above=True):
    out = []
    for (x0, z0), (x1, z1) in zip(pts, pts[1:] + pts[:1]):
        in0, in1 = (z0 >= z) == above, (z1 >= z) == above
        if in0:
            out.append((x0, z0))
        if in0 != in1:
            k = (z - z0) / (z1 - z0)
            out.append((x0 + (x1 - x0) * k, z))
    return out


def stroke(points, width):
    top, bottom = [], []
    for i, (x, z) in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dz)
        k = width / 2 * (0.55 if i in (0, len(points) - 1) else 1)
        top.append((x - dz / n * k, z + dx / n * k))
        bottom.append((x + dz / n * k, z - dx / n * k))
    return bottom + top[::-1]


def decal(name, layers, parent, loc):
    """layers: [(outline, material)], each drawn slightly in front of the previous one."""
    bm, mats = bmesh.new(), []
    for i, (pts, mat) in enumerate(layers):
        if mat not in mats:
            mats.append(mat)
        f = bm.faces.new([bm.verts.new((x, -0.003 * i, z)) for x, z in pts])
        f.material_index = mats.index(mat)
        f.normal_update()
        if f.normal.y > 0:
            f.normal_flip()
    return from_bmesh(name, bm, mats, parent, loc, smooth=False)

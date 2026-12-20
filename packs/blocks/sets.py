"""Sets for the blocks pack."""
import math
import random

import bmesh
import bpy

from kit import ball, box, clip, decal, emission_input, empty, from_bmesh, light, material, oval, ring, stroke

R = math.radians
GLOW = "#A8FF1E"


class CaveDoor:
    """A cave corridor that ends in a huge stone door with two sleeping eyes."""
    rest = {"glow": 0, "open": 0, "runes": 0, "look.x": 0, "look.z": 0, "slit": 1, "wind": 0}
    delays = {}
    door_y = 4.2
    eyes = ((-1.02, 3.30), (1.02, 3.30))
    radius = 0.60

    def __init__(self, seed):
        rng = random.Random(seed)
        self.rng = rng
        stone = [material(f"rock{i}", c, rough=0.9, grain=0.55, scale=2.6, vary=0.25) for i, c in enumerate(("#3C4654", "#465062", "#333B49"))]
        slab = material("door_stone", "#5A6472", rough=0.85, grain=0.5, scale=3.2, vary=0.22)
        trim = material("door_trim", "#737C86", rough=0.8, grain=0.45, scale=3.5, vary=0.2)
        dark = material("gap", "#07090D", rough=1)
        y = self.door_y
        # floor
        for i in range(-5, 6):
            for j in range(-6, 7):
                box("floor", (0.96, 0.96, 0.3), rng.choice(stone), None, (i, j * 1.0 - 0.5, -0.15 - rng.uniform(0, 0.035)), (rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), 0), bevel=0.04)
        # walls narrow towards the door, and an arch of boulders frames it
        for side in (-1, 1):
            for j in range(9):
                for k in range(6):
                    s = rng.uniform(0.95, 1.5)
                    box("wall", (s, rng.uniform(1.0, 1.4), rng.uniform(0.85, 1.25)), rng.choice(stone), None,
                        (side * (2.95 + rng.uniform(-0.25, 0.3) - max(0, k - 3) * 0.28), y - 0.2 - j * 1.05, 0.45 + k * 0.95),
                        [rng.uniform(-9, 9) for _ in range(3)], bevel=0.13)
        for i in range(16):
            box("roof", (rng.uniform(0.8, 1.3), rng.uniform(1, 1.6), rng.uniform(0.6, 1.5)), rng.choice(stone), None,
                (rng.uniform(-2.3, 2.3), rng.uniform(0.5, y - 0.1), rng.uniform(5.5, 6.2)), [rng.uniform(-14, 14) for _ in range(3)], bevel=0.13)
        for side in (-1, 1):
            for z, sz in ((0.25, 0.55), (0.62, 0.3)):
                box("rubble", (sz, sz, sz * 0.8), rng.choice(stone), None, (side * rng.uniform(1.75, 2.1), rng.uniform(1.6, 3.0), z * 0.6), [rng.uniform(-20, 20) for _ in range(3)], bevel=0.07)
        # door
        box("door_back", (6.4, 0.4, 6.4), dark, None, (0, y + 0.5, 3.0), bevel=0)
        for side in (-1, 1):
            for k, (z, h) in enumerate(((0.62, 1.24), (1.86, 1.2), (3.28, 1.6), (4.72, 1.24))):
                box("door_slab", (2.28, 0.5, h - 0.035), slab, None, (side * 1.16, y + 0.25, z), bevel=0.05)
            box("door_post", (0.42, 0.9, 5.6), trim, None, (side * 2.5, y + 0.05, 2.7), bevel=0.08)
            for z in (0.9, 2.1, 4.5):
                ball("stud", (0.2, 0.16, 0.2), trim, None, (side * 2.02, y - 0.02, z))
        box("lintel", (5.5, 0.95, 0.6), trim, None, (0, y + 0.05, 5.55), bevel=0.1)
        # runes
        self.runes = material("runes", GLOW, emit=0.001)
        glyphs = [[(-0.1, -0.16), (-0.1, 0.16), (0.1, 0.02)], [(0.1, 0.16), (-0.08, 0.05), (0.08, -0.05), (-0.1, -0.16)],
                  [(0, -0.17), (0, 0.17)], [(-0.1, 0.16), (0.1, 0.0), (-0.1, -0.16)], [(-0.1, 0.0), (0, 0.16), (0.1, 0.0), (0, -0.16)]]
        groove = material("rune_groove", "#1B2129", rough=1)
        spots = [(side * x, z) for side in (-1, 1) for x, z in ((0.42, 1.86), (0.95, 1.86), (1.48, 1.86), (0.42, 4.75), (0.95, 4.82), (1.48, 4.75), (0.6, 0.75), (1.3, 0.75))]
        for i, (x, z) in enumerate(spots):
            g = [(a * 1.25, b * 1.25) for a, b in glyphs[i % 5]]
            decal("rune", [(stroke(g, 0.085), groove), (stroke(g, 0.045), self.runes)], None, (x, y - 0.008, z))
        # eyes
        self.ball_mat = material("eyeball", GLOW, rough=0.2, emit=0.001)
        pupil_mat = material("eye_slit", "#050803", rough=0.2)
        lid_mat = material("eyelid", "#69727C", rough=0.85, grain=0.5, scale=4, vary=0.2)
        self.parts, r = [], self.radius
        for i, (x, z) in enumerate(self.eyes):
            side = -1 if x < 0 else 1
            root = empty("door_eye", None, (x, y, z), (0, 0, 0))
            for k in range(14):
                a = 2 * math.pi * (k + 0.5) / 14
                box("eye_ring", (0.30, 0.34, 0.24), trim, root, (math.cos(a) * (r + 0.15), -0.06, math.sin(a) * (r + 0.15)), (0, 90 - math.degrees(a), 0), bevel=0.04)
            box("eye_brow", (1.45, 0.46, 0.30), trim, root, (side * -0.05, -0.22, r + 0.26), (0, side * -15, 0), bevel=0.07)
            ball("eyeball", (2 * r * 0.95,) * 3, self.ball_mat, root)
            look = empty("look", root)
            slit = decal("slit", [(oval(0.30, 0.92, 1.5), pupil_mat)], look, (0, -r * 1.0, 0))
            for v in slit.data.vertices:  # wrap the pupil onto the ball
                v.co.y = r * 1.0 - math.sqrt(max(0, (r * 1.0) ** 2 - v.co.x**2 - v.co.z**2))
            bm = slit.data
            m2 = bmesh.new(); m2.from_mesh(bm)
            c = m2.verts.new((0, -0.004, 0)); rim = [v for v in m2.verts if v is not c]
            for f in list(m2.faces):
                vs = list(f.verts); m2.faces.remove(f)
                # inner loop keeps the fan close to the curved surface
                inner = [m2.verts.new((v.co.x * 0.5, r - math.sqrt((r * 1.0) ** 2 - (v.co.x**2 + v.co.z**2) * 0.25), v.co.z * 0.5)) for v in vs]
                for j in range(len(vs)):
                    n = (j + 1) % len(vs)
                    m2.faces.new((vs[j], vs[n], inner[n], inner[j])); m2.faces.new((inner[j], inner[n], c))
            m2.to_mesh(bm); m2.free()
            lids = []
            for up in (1, -1):
                b = bmesh.new()
                bmesh.ops.create_uvsphere(b, u_segments=40, v_segments=24, radius=r * 1.04)
                bmesh.ops.delete(b, geom=[v for v in b.verts if v.co.z * up < -1e-4], context="VERTS")
                lid = from_bmesh("eyelid", b, [lid_mat], root)
                s = lid.modifiers.new("solid", "SOLIDIFY"); s.thickness, s.offset = 0.05, 1
                lids.append((lid, up))
            lamp = light("eye_light", "SPOT", GLOW, 0, root, (0, -r - 0.1, 0), size=0.35)
            lamp.data.spot_size, lamp.data.spot_blend = R(120), 0.8
            lamp.rotation_euler = (R(-68), 0, 0)  # out of the door, slightly down
            self.parts.append((look, slit, lids, lamp))
        # light: cool moonlight from above, so silhouettes stay readable
        light("moon", "AREA", "#6E9BFF", 190, None, (-0.6, 2.6, 5.2), size=2.0, target=(0, 0, 1.4))
        light("rim", "AREA", "#4F7DFF", 120, None, (2.2, 1.8, 2.6), size=0.9, target=(0.3, 0, 1.5))
        light("door_wash", "AREA", "#5F86D8", 85, None, (0, 1.3, 5.2), size=2.2, target=(0, y, 2.6))
        light("key", "AREA", "#FFE4CC", 85, None, (-1.9, -3.6, 3.3), size=1.6, target=(0, 0, 1.6))
        light("fill", "AREA", "#7C8FD0", 16, None, (2.6, -3.6, 1.6), size=2.5, target=(0.2, 0, 1.4))
        # dust that the breath pushes towards the camera
        dust = material("dust", "#FFD9A0", emit=1.6)
        self.dust = []
        for _ in range(70):
            d = rng.uniform(0.006, 0.014)
            o = ball("dust", (d, d, d), dust, None)
            self.dust.append([o, [rng.uniform(-1.7, 1.7), rng.uniform(-2.6, 3.4), rng.uniform(0.3, 4.2)], rng.uniform(0, 30)])

    def bind(self, tracks, duration):
        self.tracks = tracks

    def update(self, t, dt, frame):
        p = {k: tr.value(t) for k, tr in self.tracks.items()}
        wind = max(0, p["wind"])
        pulse = 1 + 0.08 * math.sin(t * 5) + 0.25 * wind
        for mat, v in ((self.ball_mat, 5.0 * p["glow"] * pulse), (self.runes, 5.0 * p["runes"] * pulse)):
            s = emission_input(mat)
            s.default_value = v + 0.001
            s.keyframe_insert("default_value", frame=frame)
        for look, slit, lids, lamp in self.parts:
            look.rotation_euler = (R(-p["look.z"] * 26), 0, R(p["look.x"] * 24))
            slit.scale = (p["slit"], 1, 1)
            look.keyframe_insert("rotation_euler", frame=frame)
            slit.keyframe_insert("scale", frame=frame)
            for lid, up in lids:
                lid.rotation_euler = (R(-up * (54 if up > 0 else 46) * p["open"]), 0, 0)
                lid.keyframe_insert("rotation_euler", frame=frame)
            lamp.data.energy = 260 * p["glow"] * p["open"] * pulse
            lamp.data.keyframe_insert("energy", frame=frame)
        for d in self.dust:
            o, pos, ph = d
            pos[0] += dt * 0.07 * math.sin(t * 0.8 + ph)
            pos[1] -= dt * (0.05 + 3.6 * wind)
            pos[2] += dt * (0.04 * math.sin(t * 0.6 + ph * 2) + 0.3 * wind * math.sin(ph))
            o.location = pos
            o.keyframe_insert("location", frame=frame)
        return wind


SETS = {"cave_door": CaveDoor}

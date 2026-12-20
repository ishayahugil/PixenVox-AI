"""The shared block rig. Characters differ only by their JSON file."""
import math
import random

from kit import ball, box, clip, decal, empty, light, material, oval, ring, stroke
from anim import Spring, blink_amount, blinks, noise

R = math.radians
REST = {"body.drop": 0, "hips.sway": 0, "chest.lean": 0, "chest.turn": 0, "chest.tilt": 0, "head.nod": 0, "head.turn": 0,
        "head.tilt": 0, "shoulders": 0, "tremble": 0, "lid": 0.1, "eye.wide": 0, "pupil": 1, "eyes.x": 0, "eyes.z": 0,
        "brow.lift": 0, "brow.liftL": 0, "brow.worry": 0, "mouth.rest": "flat"}
for _s in "LR":
    REST.update({f"arm{_s}.fwd": 4, f"arm{_s}.out": 6, f"arm{_s}.twist": 0, f"arm{_s}.bend": 12})
DELAYS = {"hips": 0.0, "chest": 0.03, "head": 0.05, "armL": 0.07, "armR": 0.04}


class Character:
    rest, delays = REST, DELAYS

    def __init__(self, name, asset, position, seed):
        self.name, self.a = name, asset
        self.rng = random.Random(f"{seed}-{name}")
        self.phase = self.rng.uniform(0, 20)
        c = asset["colors"]
        self.m = {k: material(f"{name}_{k}", v, rough=0.5 if k == "skin" else 0.72, grain=0 if k in ("skin", "brow") else 0.12,
                              scale=26) for k, v in c.items()}
        self.white = material("eye_white", "#F6F4EE", rough=0.25)
        self.ink = material("ink", "#150B0D", rough=0.35)
        self.teeth = material("teeth", "#F7F1E2", rough=0.35)
        self.tongue = material("tongue", "#B8404A", rough=0.5)
        self.glint = material("glint", "#FFFFFF", emit=2.0)
        self._body(position)
        self._face()
        getattr(self, "_" + asset["outfit"])()
        getattr(self, "_" + asset["holds"])()
        self.springs = {k: Spring(*v) for k, v in {"cloth_x": (60, 5), "cloth_y": (60, 5), "hold_x": (42, 2.6), "hold_y": (42, 2.6)}.items()}
        self.last = None

    # --- build ---
    def _body(self, pos):
        s, n, m = self.a["size"], self.name, self.m
        tw, td, th = s["torso"]
        self.th, self.arm_w = th, s["arm"]
        self.root = empty(n, None, pos)
        self.body = empty(n + "_body", self.root)
        self.hips = empty(n + "_hips", self.body, (0, 0, s["leg"]))
        self.chest = empty(n + "_chest", self.hips)
        self.head = empty(n + "_head", self.chest, (0, 0, th + 0.01))
        for sx in (-1, 1):
            lw = tw * 0.47
            box(n + "_leg", (lw, td * 0.86, s["leg"]), m["pants"], self.root, (sx * tw * 0.25, 0, s["leg"] / 2), bevel=0.05)
            box(n + "_shoe", (lw * 1.08, td * 1.12, s["leg"] * 0.24), m["shoes"], self.root, (sx * tw * 0.25, -td * 0.1, s["leg"] * 0.12), bevel=0.04)
        box(n + "_torso", (tw, td, th), m["shirt"], self.chest, (0, 0, th / 2), bevel=0.07, taper=1.03)
        self.arm, self.elbow, self.hand = {}, {}, {}
        al = th * 0.50
        self.arm_len = al
        bare = self.a["outfit"] == "technician"
        for side, sx in (("R", -1), ("L", 1)):
            w = self.arm_w
            self.arm[side] = empty(f"{n}_arm{side}", self.chest, (sx * (tw / 2 + w * 0.52), 0, th - w * 0.55))
            self.arm_rest_z = th - w * 0.55
            self.elbow[side] = empty(f"{n}_elbow{side}", self.arm[side], (0, 0, -al))
            box(n + "_upper", (w, w * 1.08, al + w * 0.9), m["shirt"], self.arm[side], (0, 0, -al / 2 + w * 0.1), bevel=0.055)
            box(n + "_fore", (w * 0.94, w * 1.0, al + w * 0.5), m["skin" if bare else "shirt"], self.elbow[side], (0, 0, -al / 2 + w * 0.1), bevel=0.055)
            box(n + "_cuff", (w * 1.12, w * 1.18, w * 0.4), m["trim"], self.arm[side] if bare else self.elbow[side], (0, 0, -al * 0.86), bevel=0.03)
            self.hand[side] = empty(f"{n}_hand{side}", self.elbow[side], (0, 0, -al - w * 0.35))
            box(n + "_palm", (w * 0.92, w * 1.02, w * 0.9), m["gloves"], self.hand[side], bevel=0.05)
            box(n + "_thumb", (w * 0.34, w * 0.4, w * 0.62), m["gloves"], self.hand[side], (-sx * w * 0.42, -w * 0.42, w * 0.22), (-18, sx * 16, 0), bevel=0.03)

    def _face(self):
        w, d, h = self.a["size"]["head"]
        n, m = self.name, self.m
        box(n + "_skull", (w, d, h), m["skin"], self.head, (0, 0, h / 2), bevel=0.11)
        f = -d / 2
        big = self.a["outfit"] == "explorer"
        box(n + "_nose", (0.13, 0.13, 0.15) if big else (0.07, 0.06, 0.06), m["skin"], self.head, (0, f - 0.02, h * (0.40 if big else 0.42)), bevel=0.035)
        for sx in (-1, 1):
            box(n + "_ear", (0.07, 0.15, 0.18), m["skin"], self.head, (sx * (w / 2 + 0.015), 0.02, h * 0.46), bevel=0.03)
        self.eye, self.eye_h, self.eye_w = {}, h * 0.30, w * 0.235
        eh, ew = self.eye_h, self.eye_w
        for side, sx in (("R", -1), ("L", 1)):
            root = empty(f"{n}_eye{side}", self.head, (sx * w * 0.225, f - 0.004, h * 0.56))
            white = decal(n + "_white", [(oval(ew * 1.1, eh * 1.1, 3.2), self.ink), (oval(ew, eh, 3.2), self.white)], root, (0, 0, 0))
            pupil = decal(n + "_pupil", [(oval(ew * 0.56, eh * 0.60, 2.4), self.ink), (oval(ew * 0.15, eh * 0.16), self.glint)], root, (0, -0.010, 0))
            pupil.data.vertices.foreach_get  # highlight sits up and to one side
            for v in pupil.data.vertices[36:]:
                v.co.x -= ew * 0.11
                v.co.z += eh * 0.13
            lid = box(n + "_lid", (ew * 1.16, 0.024, 1.0), m["skin"], root, bevel=0)
            for v in lid.data.vertices:
                v.co.z -= 0.5
            lash = box(n + "_lash", (ew * 1.2, 0.034, 0.022), m["brow"], root, bevel=0.008)
            bw, bh = self.a["brow"]
            brow = box(n + "_brow", (bw, 0.07, bh), m["brow"], self.head, bevel=0.022)
            self.eye[side] = dict(root=root, white=white, pupil=pupil, lid=lid, lash=lash, brow=brow, sx=sx)
        self.brow_y, self.brow_z = f - 0.055, h * 0.56 + eh * 0.5 + self.a["brow"][1] * 0.5 + 0.012
        self._mouths(f, w / 0.78, h * 0.185)

    def _mouths(self, f, k, z):
        dark, teeth, tongue = self.ink, self.teeth, self.tongue
        P = lambda pts: [(x * k, y * k) for x, y in pts]

        def hole(w, h, p, top=0.0, low=0.0, lick=0.0):
            o = oval(w, h, p)
            inner = oval(w * 0.9, h * 0.86, p)
            L = [(P(o), dark)]
            if lick:
                L.append((P(clip(inner, -h * 0.43 + h * lick, False)), tongue))
            if top:
                L.append((P(clip(inner, h * 0.43 - h * top)), teeth))
            if low:
                L.append((P(clip(inner, -h * 0.43 + h * low, False)), teeth))
            return L

        arc = lambda w, bend, slant: [(x / 10 * w / 2, bend * ((x / 10) ** 2) + slant * x / 10) for x in range(-10, 11)]
        grim = [(x, y + 0.012 * math.sin(i * 1.1)) for i, (x, y) in enumerate(oval(0.36, 0.15, 5))]
        bars = [(P([(x - 0.004, -0.06), (x + 0.004, -0.06), (x + 0.004, 0.06), (x - 0.004, 0.06)]), dark) for x in (-0.11, -0.055, 0, 0.055, 0.11)]
        shapes = {
            "closed": [(P(stroke(arc(0.20, 0.004, 0), 0.022)), dark)],
            "flat": [(P(stroke(arc(0.19, -0.006, 0.003), 0.024)), dark)],
            "smirk": [(P(stroke(arc(0.27, 0.035, 0.028), 0.026)), dark)],
            "small": hole(0.19, 0.065, 2.6, top=0.45),
            "wide": hole(0.29, 0.105, 3.0, top=0.42, lick=0.22),
            "open": hole(0.25, 0.20, 2.5, top=0.24, lick=0.34),
            "round": hole(0.13, 0.145, 2.1, lick=0.2),
            "bite": hole(0.20, 0.07, 2.6, top=0.62),
            "grimace": [(P(grim), dark), (P([(x * 0.92, y * 0.82) for x, y in grim]), teeth)] + bars
                       + [(P([(-0.155, -0.004), (0.155, -0.004), (0.155, 0.004), (-0.155, 0.004)]), dark)],
        }
        self.mouth = {s: decal(f"{self.name}_mouth_{s}", L, self.head, (0, f - 0.006, z)) for s, L in shapes.items()}

    def _explorer(self):
        n, m = self.name, self.m
        tw, td, th = self.a["size"]["torso"]
        w, d, h = self.a["size"]["head"]
        gold = material("brass", "#C9922E", rough=0.3, metal=0.9)
        box(n + "_skirt", (tw * 1.06, td * 1.1, 0.30), m["shirt"], self.hips, (0, 0, -0.10), bevel=0.05, taper=0.94)
        box(n + "_belt", (tw * 1.06, td * 1.1, 0.10), m["shoes"], self.chest, (0, 0, 0.10), bevel=0.02)
        box(n + "_buckle", (0.15, 0.05, 0.13), gold, self.chest, (0, -td * 0.56, 0.10), bevel=0.02)
        for sx in (-1, 1):
            box(n + "_lapel", (0.17, 0.05, th * 0.62), m["trim"], self.chest, (sx * 0.14, -td * 0.52, th * 0.6), (0, sx * 11, 0), bevel=0.02)
            box(n + "_pocket", (0.22, 0.05, 0.16), m["trim"], self.chest, (sx * tw * 0.31, -td * 0.52, th * 0.36), bevel=0.025)
        box(n + "_vest", (0.2, 0.03, th * 0.7), material("vest", "#E3CFA4", rough=0.8, grain=0.1, scale=30), self.chest, (0, -td * 0.515, th * 0.55), bevel=0.01)
        box(n + "_scarf", (tw * 0.74, td * 1.22, 0.17), m["accent"], self.chest, (0, 0, th + 0.0), bevel=0.075)
        box(n + "_scarf2", (tw * 0.64, td * 1.10, 0.12), m["accent"], self.chest, (0, -0.01, th + 0.075), (0, 5, 0), bevel=0.055)
        self.cloth = []
        p = empty(n + "_tail0", self.chest, (0.17, -td * 0.62, th - 0.02), (0, -9, 0))
        for i in range(2):
            box(n + "_tail", (0.17 - i * 0.015, 0.055, 0.25), m["accent"], p, (0, 0, -0.12), bevel=0.025)
            self.cloth.append((p, tuple(p.rotation_euler), 1.0 + i * 0.6))
            p = empty(n + "_tail1", p, (0, 0, -0.225))
        hair = m["hair"]
        box(n + "_hairtop", (w * 1.06, d * 1.06, 0.17), hair, self.head, (0, 0.02, h + 0.045), bevel=0.06)
        box(n + "_hairback", (w * 1.06, 0.16, h * 0.82), hair, self.head, (0, d / 2 - 0.01, h * 0.62), bevel=0.05)
        for i, (x, z, r, sc) in enumerate([(-0.27, 0.05, -14, 1), (-0.08, 0.1, -8, 1.25), (0.14, 0.11, 8, 1.3), (0.30, 0.05, 17, 0.95)]):
            box(n + "_tuft", (0.23, 0.30, 0.16 * sc), hair, self.head, (x, -d * 0.34, h + z + 0.055), (14, r, 0), bevel=0.055)
        for sx in (-1, 1):
            box(n + "_burn", (0.08, 0.20, 0.30), hair, self.head, (sx * w * 0.505, -d * 0.12 + 0.05, h * 0.80), bevel=0.03)

    def _technician(self):
        n, m = self.name, self.m
        tw, td, th = self.a["size"]["torso"]
        w, d, h = self.a["size"]["head"]
        box(n + "_overall", (tw * 1.05, td * 1.07, th * 0.40), m["pants"], self.chest, (0, 0, th * 0.18), bevel=0.05)
        box(n + "_bib", (tw * 0.66, 0.06, th * 0.5), m["pants"], self.chest, (0, -td * 0.52, th * 0.55), bevel=0.025)
        box(n + "_bibpocket", (tw * 0.34, 0.05, th * 0.22), m["trim"], self.chest, (0, -td * 0.60, th * 0.56), bevel=0.02)
        for sx in (-1, 1):
            box(n + "_strap", (0.10, td * 1.1, 0.06), m["pants"], self.chest, (sx * tw * 0.27, 0, th), bevel=0.02)
            box(n + "_strapf", (0.10, 0.06, th * 0.34), m["pants"], self.chest, (sx * tw * 0.27, -td * 0.53, th * 0.83), bevel=0.02)
            ball(n + "_button", (0.07, 0.05, 0.07), m["accent"], self.chest, (sx * tw * 0.27, -td * 0.6, th * 0.76))
        box(n + "_neck", (tw * 0.5, td * 0.8, 0.08), m["shirt"], self.chest, (0, 0, th), bevel=0.03)
        hair = m["hair"]
        box(n + "_hairtop", (w * 1.07, d * 1.07, 0.18), hair, self.head, (0, 0.01, h - 0.02), bevel=0.07)
        box(n + "_hairback", (w * 1.07, 0.18, h * 0.9), hair, self.head, (0, d / 2 - 0.02, h * 0.55), bevel=0.06)
        for sx in (-1, 1):
            box(n + "_lock", (0.10, 0.24, h * 0.62), hair, self.head, (sx * w * 0.51, -d * 0.16, h * 0.66), bevel=0.04)
        for x, r, ww in ((-0.20, -10, 0.30), (0.10, 12, 0.38)):
            box(n + "_fringe", (ww, 0.10, 0.15), hair, self.head, (x, -d * 0.52, h * 0.965), (0, r, 0), bevel=0.045)
        strap = material("strap", "#3A2A20", rough=0.7)
        box(n + "_gstrap", (w * 1.11, d * 1.11, 0.075), strap, self.head, (0, 0.0, h + 0.005), (8, 0, 0), bevel=0.03)
        glass = material("goggle_glass", "#123B44", rough=0.08)
        for sx in (-1, 1):
            g = empty(n + "_gog", self.head, (sx * 0.155, -d * 0.56, h + 0.05), (-16, 0, 0))
            ring(n + "_rim", 0.095, 0.045, 0.11, m["accent"], g)
            ball(n + "_lens", (0.20, 0.08, 0.20), glass, g)
        box(n + "_bridge", (0.10, 0.05, 0.05), m["accent"], self.head, (0, -d * 0.575, h + 0.05), bevel=0.015)
        self.cloth = []
        p = empty(n + "_pony0", self.head, (0.20, d * 0.42, h + 0.06), (8, 62, 0))
        ring(n + "_tie", 0.06, 0.05, 0.08, m["accent"], p, (0, 0, 0.02), (90, 0, 0), seg=20)
        for i in range(3):
            s = (0.22, 0.26, 0.17)[i]
            box(n + "_pony", (s, s, 0.24), hair, p, (0, 0, 0.12), bevel=0.06)
            self.cloth.append((p, tuple(p.rotation_euler), 0.5 + i * 0.35))
            p = empty(n + "_ponyn", p, (0, 0, 0.19), (0, 34, 0))

    def _lantern(self):
        metal = material("lantern_metal", "#4A3A2A", rough=0.35, metal=0.8)
        self.flame = material("flame", "#FF9A3C", emit=14)
        self.holder = empty(self.name + "_lantern", self.hand["L"])
        self.holder_ref = empty(self.name + "_lantern_ref")
        c = self.holder.constraints.new("COPY_ROTATION")
        c.target = self.holder_ref
        ring("lantern_handle", 0.10, 0.018, 0.02, metal, self.holder, (0, 0, -0.14), seg=24)
        box("lantern_cap", (0.22, 0.22, 0.07), metal, self.holder, (0, 0, -0.26), bevel=0.02, taper=0.6)
        box("lantern_base", (0.24, 0.24, 0.05), metal, self.holder, (0, 0, -0.56), bevel=0.015)
        for x in (-0.09, 0.09):
            for y in (-0.09, 0.09):
                box("lantern_post", (0.022, 0.022, 0.28), metal, self.holder, (x, y, -0.42), bevel=0.006)
        core = box("lantern_core", (0.11, 0.11, 0.20), self.flame, self.holder, (0, 0, -0.42), bevel=0.05)
        core.visible_shadow = False
        self.lamp = light("lantern_light", "POINT", "#FFA45A", 55, self.holder, (0, 0, -0.42), size=0.07)
        self.lamp2 = light("lantern_face_light", "POINT", "#FFB070", 14, self.holder, (0.0, -0.45, 0.25), size=0.3)

    def _scanner(self):
        shell = material("scanner_shell", "#E8E2D0", rough=0.35)
        dark = material("scanner_dark", "#23303A", rough=0.4)
        self.screen = material("scanner_screen", "#4FE3FF", emit=5)
        self.led = material("scanner_led", "#FF5A2A", emit=6)
        s = empty("scanner", self.chest, (0, -0.40, 0.40), (28, 0, 0))
        self.holder = s
        box("scanner_body", (0.34, 0.09, 0.27), shell, s, bevel=0.035)
        box("scanner_back", (0.22, 0.04, 0.15), dark, s, (0, -0.045, 0), bevel=0.02)
        box("scanner_face", (0.27, 0.02, 0.19), self.screen, s, (0, 0.045, 0.01), bevel=0.01)
        box("scanner_ant", (0.022, 0.022, 0.20), dark, s, (0.13, 0, 0.22), (0, 10, 0), bevel=0.008)
        ball("scanner_led", (0.055, 0.055, 0.055), self.led, s, (0.147, 0, 0.33))
        self.lamp = light("scanner_light", "POINT", "#6FE6FF", 3.5, s, (0, 0.16, 0.10), size=0.12)

    # --- animate ---
    def bind(self, tracks, lines, duration):
        self.tracks, self.lines = tracks, lines
        self.blink_times = blinks(duration, self.rng)

    def update(self, t, dt, frame, wind):
        p = {k: tr.value(t) for k, tr in self.tracks.items()}
        key = lambda o, path: o.keyframe_insert(path, frame=frame)
        talk, shape = 0.0, p["mouth.rest"]
        for l in self.lines:
            i = int((t - l["at"]) * l["fps"] + 1e-6)
            if l["at"] <= t and i < len(l["mouth"]):
                shape, talk = l["mouth"][i], l["env"][i]
        self.talk = getattr(self, "talk", 0.0) + (talk - getattr(self, "talk", 0.0)) * 0.35
        talk, ph = self.talk, self.phase
        breath = math.sin(t * 2 * math.pi / 2.6 + ph)
        calm = 1 - 0.7 * p["tremble"]
        sh = p["tremble"]
        jx, jy = sh * math.sin(t * 71) * 0.006, sh * math.sin(t * 83 + 1) * 0.5

        self.body.location = (0.012 * noise(t * 0.5, ph) + jx, 0, -p["body.drop"])
        self.hips.rotation_euler = (0, R(p["hips.sway"] + 0.8 * noise(t * 0.6, ph + 2)), 0)
        self.chest.rotation_euler = (R(p["chest.lean"] + 0.9 * breath * calm - 2.0 * talk), R(p["chest.tilt"]), R(p["chest.turn"] + 1.2 * noise(t * 0.7, ph + 3)))
        s = 1 + 0.008 * breath * calm
        self.chest.scale = (s, s, 1 + 0.006 * breath * calm)
        nod = p["head.nod"] - 5.5 * talk * calm + 1.0 * noise(t * 0.8, ph + 5)
        tilt = p["head.tilt"] + 1.1 * noise(t * 0.6, ph + 7) + 2.0 * talk * math.sin(t * 5 + ph)
        turn = p["head.turn"] + 1.4 * noise(t * 0.55, ph + 9)
        self.head.rotation_euler = (R(nod + jy), R(tilt + jy * 0.7), R(turn))
        for o in (self.body,):
            key(o, "location")
        for o in (self.hips, self.chest, self.head):
            key(o, "rotation_euler")
        key(self.chest, "scale")

        for side, sx in (("R", -1), ("L", 1)):
            q = lambda c: p[f"arm{side}.{c}"]
            a = self.arm[side]
            a.location.z = self.arm_rest_z + p["shoulders"] + 0.006 * breath * calm
            a.rotation_euler = (R(-q("fwd") - 2 * talk + jy), R(-sx * (q("out") + breath * 0.8 * calm)), R(-sx * q("twist")))
            self.elbow[side].rotation_euler = (R(-q("bend") - 4 * talk + 1.5 * noise(t * 0.9, ph + sx) + jy), 0, 0)
            key(a, "location"), key(a, "rotation_euler"), key(self.elbow[side], "rotation_euler")

        lid = max(p["lid"], blink_amount(t, self.blink_times) * (1 if p["eye.wide"] < 0.3 else 0))
        ws = 1 + 0.24 * p["eye.wide"]
        dart = 0.06 * noise(t * 0.9, ph + 11)
        for side, e in self.eye.items():
            sx, eh, ew = e["sx"], self.eye_h * ws, self.eye_w
            e["white"].scale = (1 + 0.16 * p["eye.wide"], 1, ws)
            pu = p["pupil"] * (1 + 0.04 * sh * math.sin(t * 60))
            e["pupil"].scale = (pu, 1, pu)
            e["pupil"].location = ((p["eyes.x"] + dart) * ew * 0.21, -0.010, p["eyes.z"] * self.eye_h * 0.19)
            cover = max(0.001, eh * 1.12 * lid)
            e["lid"].location, e["lid"].scale = (0, -0.013, eh * 0.56), (1 + 0.1 * p["eye.wide"], 1, cover)
            e["lash"].location = (0, -0.015, eh * 0.56 - cover)
            lift = p["brow.lift"] + (p["brow.liftL"] if side == "L" else 0) + 0.5 * talk - 0.35 * max(0, lid - p["lid"])
            e["brow"].location = (sx * self.a["size"]["head"][0] * 0.23, self.brow_y, self.brow_z + 0.045 * lift + (ws - 1) * self.eye_h * 0.5)
            e["brow"].rotation_euler = (0, R(sx * (p["brow.worry"] - 5 * (1 - p["eye.wide"]))), 0)
            for o, paths in ((e["white"], ["scale"]), (e["pupil"], ["scale", "location"]), (e["lid"], ["scale", "location"]),
                             (e["lash"], ["location"]), (e["brow"], ["location", "rotation_euler"])):
                for path in paths:
                    key(o, path)
        for s_name, o in self.mouth.items():
            hide = s_name != shape
            if frame <= 1 or o.hide_render != hide:
                o.hide_render = hide
                o.keyframe_insert("hide_render", frame=frame)

        # cloth, hair and the hanging lantern lag behind the body
        lean, turn_total = p["chest.lean"] + nod * 0.6 - 2 * talk, p["chest.turn"] + turn
        now = (lean, turn_total, p["armL.fwd"] + p["armL.bend"] + p["chest.lean"])
        v = [0, 0, 0] if self.last is None else [(a - b) / dt for a, b in zip(now, self.last)]
        self.last = now
        gust = wind * (1 + 0.35 * math.sin(t * 23 + ph) + 0.2 * math.sin(t * 37))
        cx = self.springs["cloth_x"].step(-v[0] * 4.0 - gust * 2100, dt)
        cy = self.springs["cloth_y"].step(-v[1] * 4.0 + gust * 500 * math.sin(t * 13 + ph), dt)
        for o, rest, k in self.cloth:
            lim = lambda a: max(-70, min(70, a))
            o.rotation_euler = (rest[0] + R(lim(cx * k)), rest[1] + R(lim(cy * k * 0.7)), rest[2])
            key(o, "rotation_euler")
        flick = 1 + 0.05 * noise(t * 5, 3) + 0.04 * noise(t * 11, 8) - 0.45 * wind * (0.6 + 0.4 * math.sin(t * 41))
        if self.a["holds"] == "lantern":
            hx = self.springs["hold_x"].step(-v[2] * 3.0 - gust * 750, dt)
            hy = self.springs["hold_y"].step(-v[1] * 1.5 + 25 * noise(t, 4), dt)
            self.holder_ref.rotation_euler = (R(hx), R(hy), R(12))
            key(self.holder_ref, "rotation_euler")
            self.lamp.data.energy, self.lamp2.data.energy = 55 * flick, 14 * flick
            key(self.lamp.data, "energy"), key(self.lamp2.data, "energy")
        else:
            from kit import emission_input
            led = emission_input(self.led)
            led.default_value = 14 if (t % 0.5) < 0.14 else 0.4
            led.keyframe_insert("default_value", frame=frame)

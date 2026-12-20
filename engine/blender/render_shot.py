"""Runs inside Blender: build one shot from a job file and render its missing frames.

blender --background --factory-startup --python render_shot.py -- job.json"""
import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import bpy
from mathutils import Vector

warnings.filterwarnings("ignore", category=DeprecationWarning)
job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
root = Path(job["root"])
sys.path[:0] = [str(root / "engine/blender"), str(root / "engine"), str(root / "packs" / job["shot"]["pack"])]
import anim  # noqa: E402
from rig import Character  # noqa: E402
from sets import SETS  # noqa: E402


def setup(scene, shot, prof):
    r, e = scene.render, scene.eevee
    scene.frame_start, scene.frame_end = 1, shot["frames"]
    r.fps = shot["fps"]
    r.resolution_x, r.resolution_y, r.resolution_percentage = prof["width"], prof["height"], 100
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"
    e.taa_render_samples, e.use_raytracing = prof["samples"], True
    e.use_shadows = True
    e.volumetric_tile_size, e.volumetric_samples = "4", 96
    e.volumetric_start, e.volumetric_end = 0.5, 12
    r.use_motion_blur, r.motion_blur_shutter = prof["motion_blur"], 0.35
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.35
    w = bpy.data.worlds.new("world")
    scene.world = w
    if not w.node_tree:
        w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.03, 0.05, 0.1, 1), 0.5
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Density"].default_value, vol.inputs["Anisotropy"].default_value = 0.014, 0.3
    vol.inputs["Color"].default_value = (0.6, 0.75, 1, 1)
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    g = bpy.data.node_groups.new("finish", "CompositorNodeTree")
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers, glare, end = g.nodes.new("CompositorNodeRLayers"), g.nodes.new("CompositorNodeGlare"), g.nodes.new("NodeGroupOutput")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Threshold"].default_value, glare.inputs["Strength"].default_value, glare.inputs["Size"].default_value = 1.2, 0.35, 0.45
    g.links.new(layers.outputs["Image"], glare.inputs["Image"])
    g.links.new(glare.outputs["Image"], end.inputs[0])
    scene.compositing_node_group = g


def build(scene, shot):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    actions, fps, dt = job["actions"], shot["fps"], 1 / shot["fps"]
    stage = SETS[shot["set"]](shot["seed"])
    stage.bind(anim.tracks_for("set", shot["cues"], actions, stage.rest, stage.delays), shot["duration"])
    cast = []
    for c in shot["characters"]:
        ch = Character(c["id"], job["assets"][c["asset"]], c["position"], shot["seed"])
        lines = [dict(l, fps=fps) for l in shot["lines"] if l["character"] == c["id"]]
        ch.bind(anim.tracks_for(c["id"], shot["cues"], actions, ch.rest, ch.delays), lines, shot["duration"])
        cast.append(ch)
    cam_data = bpy.data.cameras.new("camera")
    cam = bpy.data.objects.new("camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.rotation_mode = "QUATERNION"
    cam_data.dof.use_dof, cam_data.dof.aperture_fstop, cam_data.clip_start = True, 1.8, 0.05
    keys = shot["camera"]
    times = [k["at"] for k in keys]
    at = lambda field, t: Vector([anim.curve(times, [k[field][i] for k in keys], t) for i in range(3)])
    prev = None
    for f in range(1, shot["frames"] + 1):
        t = (f - 1) * dt
        wind = stage.update(t, dt, f)
        for ch in cast:
            ch.update(t, dt, f, wind)
        n = lambda s, k=1.0: anim.noise(t * k, s)
        pos = at("position", t) + Vector((n(1), n(2), n(3))) * 0.010
        look = at("look", t) + Vector((n(4, 0.8), 0, n(5, 0.8))) * 0.010
        q = (look - pos).to_track_quat("-Z", "Y")
        if prev and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        cam.location, cam.rotation_quaternion = pos, q
        cam_data.lens = anim.curve(times, [k["lens"] for k in keys], t)
        cam_data.dof.focus_distance = max(0.3, (at("focus", t) - pos).dot((look - pos).normalized()))
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam_data.keyframe_insert("lens", frame=f)
        cam_data.dof.keyframe_insert("focus_distance", frame=f)


scene = bpy.context.scene
t0 = time.time()
setup(scene, job["shot"], job["profile"])
build(scene, job["shot"])
built = time.time() - t0
if job.get("save_blend"):
    bpy.ops.wm.save_as_mainfile(filepath=job["save_blend"])
frames_dir, times = Path(job["frames_dir"]), []
for f in job["frames"]:
    final = frames_dir / f"{f:04d}.png"
    part = frames_dir / f"part_{f:04d}.png"
    t1 = time.time()
    scene.frame_set(f)
    scene.render.filepath = str(part)
    bpy.ops.render.render(write_still=True)
    os.replace(part, final)  # a frame exists only when it is complete
    times.append(time.time() - t1)
Path(job["report"]).write_text(json.dumps({
    "blender": bpy.app.version_string, "build_s": round(built, 1), "rendered": len(times),
    "s_per_frame": round(sum(times[1:]) / max(1, len(times) - 1), 2)}), encoding="utf-8")

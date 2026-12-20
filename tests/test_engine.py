import copy
import json
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

from engine import __main__ as cli, anim, captions, mouth, spec, voice
from engine.config import ROOT

SHOT = ROOT / "projects/ancient-engine/shot.json"


class SpecTests(unittest.TestCase):
    def setUp(self):
        self.s = spec.load_json(SHOT)
        self.pack = spec.load_pack("blocks")

    def bad(self, change):
        s = copy.deepcopy(self.s)
        change(s)
        with self.assertRaises(spec.SpecError):
            spec.validate(s, self.pack)

    def test_real_shot_is_valid(self):
        spec.validate(self.s, self.pack)

    def test_rejects_mistakes(self):
        self.bad(lambda s: s.pop("fps"))
        self.bad(lambda s: s["cues"][0].update(action="nope"))
        self.bad(lambda s: s["cues"][0].update(actor="nobody"))
        self.bad(lambda s: s["cues"][0].update(at="line_9.end+1"))
        self.bad(lambda s: s["camera"][0].update(look=[0, 1]))
        self.bad(lambda s: s.update(set="moon"))

    def test_times_follow_audio_length(self):
        a = spec.resolve(self.s, {"moss_1": 4, "pixel_1": 1})
        b = spec.resolve(self.s, {"moss_1": 5, "pixel_1": 1})
        self.assertAlmostEqual(b["lines"][1]["at"] - a["lines"][1]["at"], 1)
        self.assertEqual(b["frames"] - a["frames"], 30)

    def test_length_check(self):
        script, target = {"lines": [{"id": "a", "hold": 2}, {"id": "b"}]}, {"min_s": 40, "max_s": 50, "lead_s": 0}
        self.assertIn("too short", spec.length(script, {"a": 10, "b": 10}, target)[1])
        self.assertEqual(spec.length(script, {"a": 30, "b": 12}, target), (44.5, "within target"))
        self.assertIn("3 parts", spec.length(script, {"a": 100, "b": 12}, target)[1])

    def test_every_action_uses_known_channels(self):
        known = set((ROOT / "packs/blocks/rig.py").read_text(encoding="utf-8").replace("'", '"').split('"'))
        known |= set((ROOT / "packs/blocks/sets.py").read_text(encoding="utf-8").split('"'))
        for name, steps in self.pack["actions"].items():
            for st in steps:
                for ch in st["set"]:
                    if not ch.startswith("arm"):
                        self.assertIn(ch, known, name)


class AnimTests(unittest.TestCase):
    def test_moves_blend_without_jumps(self):
        tr = anim.Track(0)
        tr.add(0, 1, 10, "smooth")
        tr.add(0.5, 1, -5, "smooth")
        tr.build()
        self.assertLess(abs(tr.value(0.5001) - tr.value(0.4999)), 0.05)
        self.assertAlmostEqual(tr.value(3), -5)

    def test_camera_curve_hits_keys_and_never_overshoots(self):
        ts, vs = [0, 1, 2, 3], [0, 4, 4, 1]
        for t, v in zip(ts, vs):
            self.assertAlmostEqual(anim.curve(ts, vs, t), v)
        self.assertTrue(all(-1e-9 <= anim.curve(ts, vs, i / 50) <= 4 + 1e-9 for i in range(151)))


class FileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def wav(self, name="a.wav"):
        p = self.dir / name
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
            w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(i * 0.05)) if i < 24000 or i > 36000 else 0) for i in range(60000)))
        return p

    def test_mouth_closes_in_silence_and_moves_in_speech(self):
        env = mouth.envelope(self.wav(), 30)
        shapes = mouth.track("Relax. Empty for centuries.", env)
        self.assertEqual(len(shapes), len(env))
        self.assertEqual(set(shapes[33:43]), {"closed"})
        self.assertGreater(len(set(shapes[:30])), 2)

    def test_finished_take_is_reused_and_text_change_makes_a_new_one(self):
        s, pack = spec.load_json(SHOT), spec.load_pack("blocks")
        calls = []

        def fake(jobs, tts, folder):
            calls.append(len(jobs))
            for j in jobs:
                Path(j["out"]).write_bytes(self.wav("src.wav").read_bytes())

        cfg = cli.config.load()
        with mock.patch.dict(voice.ADAPTERS, qwen3=fake):
            voice.make(s, pack, cfg, self.dir / "v")
            voice.make(s, pack, cfg, self.dir / "v")
            s["lines"][1]["text"] = "Different."
            voice.make(s, pack, cfg, self.dir / "v")
        self.assertEqual(calls, [2, 1])

    def test_captions_keep_every_word_in_order_without_overlap(self):
        text = "Relax. This cave has been empty for centuries."
        items = captions.cues([{"text": text, "at": 0.5, "env": mouth.envelope(self.wav(), 30)}], 30, 4, 18)
        self.assertEqual(" ".join(t for _, _, t in items), text)
        self.assertTrue(all(a < b for a, b, _ in items))
        self.assertTrue(all(x[1] <= y[0] for x, y in zip(items, items[1:])))
        self.assertGreaterEqual(items[1][0], 2.0)  # the second phrase waits for the pause to end
        self.assertIn("00:00:00,500 -->", captions.srt(items))

    def project(self):
        p = cli.Project.__new__(cli.Project)
        p.dir, p.path, p.manifest = self.dir, self.dir / "manifest.json", {"id": "t", "steps": {}}
        return p

    def test_failed_step_is_not_marked_done(self):
        p = self.project()
        with self.assertRaises(RuntimeError):
            p.step("x", mock.Mock(side_effect=RuntimeError("boom")))
        self.assertEqual(json.loads(p.path.read_text(encoding="utf-8"))["steps"]["x"]["status"], "failed")

    def test_render_resumes_only_missing_frames(self):
        p = self.project()
        p.cfg, p.look = cli.config.load(), "x"
        p.shot, p.assets, p.pack, p.spec = {"frames": 4, "fps": 30}, {}, {"actions": {}}, {}
        seen = []

        def blender(args, **_):
            job = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
            seen.append(job["frames"])
            for f in job["frames"][:2]:
                (Path(job["frames_dir"]) / f"{f:04d}.png").write_bytes(b"x")
            if len(job["frames"]) <= 2:
                Path(job["report"]).write_text("{}", encoding="utf-8")
            return mock.Mock(returncode=0)

        with mock.patch.object(cli.subprocess, "run", blender):
            with self.assertRaises(RuntimeError):
                p.render("preview")
            p.render("preview")
        self.assertEqual(seen, [[1, 2, 3, 4], [3, 4]])


if __name__ == "__main__":
    unittest.main()

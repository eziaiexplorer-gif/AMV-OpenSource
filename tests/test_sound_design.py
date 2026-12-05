import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import wave
from array import array
import math

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from sound_design import RATE, fit_clip, mix_sound_plan, pcm, validate_sound_plan


def fixtures():
    timeline = {"fps": 60, "totalFrames": 120, "audioMode": "sfx", "scenes": [
        {"round": 1, "startFrame": 0, "endFrame": 60, "captionTiming": "supplied",
         "wordTokens": [{"id": "w_0_0", "startFrame": 32}]},
        {"round": 2, "startFrame": 60, "endFrame": 120}]}
    event = {"id": "quiet-tap", "scene": 1, "action": "Tap", "reason": "Button responds", "kind": "ui",
             "durationFrames": 12, "startFrame": 32, "gainDb": -12, "fadeInMs": 6, "fadeOutMs": 50, "assetId": "tap"}
    return timeline, {"version": 1, "mode": "contextual", "bedDb": -40,
                      "sceneFrames": [[0, 60], [60, 120]], "events": [event]}


class SoundPlanTests(unittest.TestCase):
    def setUp(self):
        self.timeline, self.plan = fixtures()
        self.cue = self.plan["events"][0]

    def test_narration_rounds_use_sample_clock_at_fractional_second_boundaries(self):
        from timeline_tools import load_scene_audio_manifest
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root/"phrase.wav"
            with wave.open(str(path),"wb") as voice:
                voice.setparams((1,2,48000,0,"NONE","PCM"))
                voice.writeframes(bytes(2*216800))  # exactly 271 video frames at 60 fps
            manifest = root/"audio.json"
            manifest.write_text(json.dumps([{"file":path.name}]*2))
            timeline = dict(fps=60, scenes=[dict(narration="Satu."), dict(narration="Dua.")])
            load_scene_audio_manifest(timeline, root, manifest)
            self.assertEqual([s["endFrame"] for s in timeline["scenes"]],[271,542])

    def test_invalid_cues(self):
        for changes in ({"gainDb": float("nan")}, {"gainDb": 8}, {"durationFrames": 0},
                        {"durationFrames": 90}, {"startFrame": 60}, {"scene": 3},
                        {"fadeOutMs": 2000}, {"assetId": "unknown"}, {"loop": 1},
                        {"file": "second.wav"}):
            with self.subTest(changes=changes):
                bad = copy.deepcopy(self.plan)
                bad["events"][0].update(changes)
                with self.assertRaises(ValueError):
                    validate_sound_plan(bad, self.timeline)
        self.plan["events"].append(dict(self.cue))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_sound_plan(self.plan, self.timeline)

    def test_retime_and_word_anchor(self):
        self.timeline["scenes"][0]["endFrame"] = 62
        with self.assertRaisesRegex(ValueError, "retimed"):
            validate_sound_plan(self.plan, self.timeline)
        self.plan.pop("sceneFrames")
        self.cue.pop("startFrame")
        self.cue["wordId"] = "w_0_0"
        self.timeline["scenes"][0]["wordTokens"][0]["startFrame"] = 36
        event, = validate_sound_plan(self.plan, self.timeline)
        self.assertEqual(event["onsetSample"], 28800)
        self.timeline["scenes"][0]["captionTiming"] = "estimated"
        with self.assertRaisesRegex(ValueError, "token"):
            validate_sound_plan(self.plan, self.timeline)

    def test_loop_has_exact_length_and_blended_seam(self):
        source = array("f", [i / 2400 for i in range(2400)])
        result, repeats, overlap = fit_clip(source, 6900, True)
        self.assertEqual(len(result), 6900)
        self.assertEqual(repeats, 4)
        self.assertEqual(overlap, 480)
        self.assertLess(max(abs(a-b) for a,b in zip(result,result[1:])), .01)
        with self.assertRaises(ValueError):
            fit_clip(source, 6900, False)

    @unittest.skipUnless(shutil.which("ffmpeg"), "Requires FFmpeg")
    def test_determinism_and_exact_master_stems(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "plan.json"
            path.write_text(json.dumps(self.plan))
            first = root / "a/assets/audio/master_mix.wav"
            second = root / "b/assets/audio/master_mix.wav"
            mix_sound_plan(self.timeline, path, first)
            mix_sound_plan(self.timeline, path, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            def samples(p):
                with wave.open(str(p), "rb") as f:
                    self.assertEqual(f.getframerate(), RATE)
                    result = array("h")
                    result.frombytes(f.readframes(f.getnframes()))
                    return result
            master, off, sfx = map(samples, (first, first.with_name("sfx_off.wav"), first.with_name("sfx.wav")))
            self.assertEqual(len(master), 96000)
            self.assertGreater(max(sfx), 0)
            self.assertEqual(sfx[:25600], array("h", [0])*25600)
            self.assertLessEqual(max(abs(a-b-c) for a,b,c in zip(master,off,sfx)), 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "Requires FFmpeg")
    def test_required_asset_optional_fallback_and_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "plan.json"
            out = root / "assets/audio/master_mix.wav"
            self.cue.pop("assetId")
            self.cue.update(file="../forbidden.wav", license="Test")
            path.write_text(json.dumps(self.plan))
            with self.assertRaisesRegex(ValueError, "inside"):
                mix_sound_plan(self.timeline, path, out)
            self.cue["file"] = "optional.wav"
            (root / "optional.wav").write_bytes(b"invalid data")
            path.write_text(json.dumps(self.plan))
            with self.assertRaisesRegex(ValueError, "required WAV"):
                mix_sound_plan(self.timeline, path, out)
            self.cue["optional"] = True
            (root / "optional.wav").unlink()
            path.write_text(json.dumps(self.plan))
            mix_sound_plan(self.timeline, path, out)
            manifest = json.loads(out.with_name("mix_manifest.json").read_text())
            self.assertEqual(manifest["mixed"], [])
            self.assertEqual(manifest["omitted"][0]["id"], "quiet-tap")

    @unittest.skipUnless(shutil.which("ffmpeg"), "Requires FFmpeg")
    def test_silent_and_voice_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "plan.json"
            out = root / "assets/audio/master_mix.wav"
            silent = {"version": 1, "mode": "silent", "bedDb": None, "events": []}
            path.write_text(json.dumps(silent))
            mix_sound_plan(self.timeline, path, out)
            with wave.open(str(out), "rb") as f:
                self.assertEqual(f.readframes(f.getnframes()), bytes(192000))
            self.timeline["audioMode"] = "narration"
            with self.assertRaisesRegex(ValueError, "Silent"):
                mix_sound_plan(self.timeline, path, out)
            for i, scene in enumerate(self.timeline["scenes"]):
                scene["audioFile"] = f"voice-{i}.wav"
                pcm(root / scene["audioFile"], array("f", (.12*math.sin(n/36) for n in range(40000))))
            path.write_text(json.dumps(self.plan))
            mix_sound_plan(self.timeline, path, out)
            manifest = json.loads(out.with_name("mix_manifest.json").read_text())
            self.assertGreater(manifest["peakDuckDb"]["bed"], 5)
            self.assertGreater(manifest["peakDuckDb"]["sfx"], 3)
            self.assertEqual(len(manifest["narrationTracks"]), 2)

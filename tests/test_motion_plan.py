import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from author_motion import build_authored_project


class MotionPlanTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.art = self.root / "artwork"
        self.art.mkdir()
        (self.art / "artwork.js").write_text("window.StudioArtwork = { paint() {} };")
        self.plan = {
            "version": 1,
            "tracks": {"object": [
                {"frame": 10, "value": [0, 0]},
                {"frame": 34, "value": [1, 1], "ease": "smooth"},
                {"frame": 91, "value": [1, 1]},
            ]},
            "sound": {"bedDb": None, "actions": [
                {"id": "move", "track": "object", "segment": 0, "action": "travel",
                 "material": "air", "intensity": .8, "reason": "Movement into shot."},
                {"id": "contact", "track": "object", "segment": 0, "action": "impact",
                 "material": "metal", "intensity": .8, "reason": "The object finds its slot."},
            ]},
        }

    def build(self):
        (self.art / "motion-plan.json").write_text(json.dumps(self.plan))
        return build_authored_project("RONDE 1: Action timing.", self.art, self.root / "out", round_seconds=2)

    def test_actual_build_derives_sfx_span_contact_and_material(self):
        self.build()
        project = self.root / "out"
        timeline = json.loads((project / "src/timeline.json").read_text())
        self.assertEqual(timeline["authoredMotion"]["tracks"]["object"][1]["frame"], 34)
        mix = json.loads((project / "assets/audio/mix_manifest.json").read_text())
        movement, contact = mix["mixed"]
        self.assertEqual((movement["resolvedFrame"], movement["durationFrames"]), (10, 24))
        self.assertEqual((contact["onsetSample"], contact["assetId"]), (27200, "metal_contact"))
        attachment = timeline["authoredMotion"]["actionSfx"]
        self.assertEqual(attachment["file"], "assets/audio/action_sfx.wav")
        self.assertEqual(len(attachment["sha256"]), 64)
        self.assertTrue((project / attachment["file"]).is_file())

    def test_variable_music_markers_drive_both_visual_and_audio_contacts(self):
        self.plan["beatTimes"] = [.14, .58, 1.42]
        keys = self.plan["tracks"]["object"]
        for i,key in enumerate(keys):
            del key["frame"]
            key["beat"] = i
        self.build()
        root = self.root / "out"
        timeline = json.loads((root/"src/timeline.json").read_text())
        self.assertEqual([k["frame"] for k in timeline["authoredMotion"]["tracks"]["object"]], [8,35,85])
        mix = json.loads((root/"assets/audio/mix_manifest.json").read_text())
        self.assertEqual(mix["mixed"][1]["onsetSample"], 28000)
        (self.root / "out").rename(self.root / "first-build")
        keys[0]["frame"] = 2
        with self.assertRaisesRegex(ValueError, "choose frame"):
            self.build()

    def test_local_music_transients_reach_the_same_frames_as_visual_keys(self):
        import math
        import wave
        from array import array
        from audio_analysis import frame_envelope
        beats = [.2, .63, 1.36]
        rate = 16000
        pcm = array("h", [0]) * (2*rate)
        for i, beat in enumerate(beats):
            for j in range(rate//10):
                pcm[round(beat*rate)+j] = round(14000*math.sin(2*math.pi*(330+110*i)*j/rate))
        with wave.open(str(self.root/"motif.wav"),"wb") as out:
            out.setparams((1,2,rate,0,"NONE","PCM"))
            out.writeframes(pcm.tobytes())
        plan = {"version":1,"beatTimes":beats,"tracks":{"signal":[
            {"beat":i,"value":[i]} for i in range(3)]}}
        (self.art/"motion-plan.json").write_text(json.dumps(plan))
        score = {"version":1,"mode":"contextual","bedDb":None,"sceneFrames":[[0,120]],"events":[{
            "id":"bell","kind":"ambience","scene":1,"action":"Play motif","reason":"Score for movement",
            "durationFrames":120,"startFrame":0,"file":"motif.wav","license":"Original test signal",
            "gainDb":-12,"fadeInMs":2,"fadeOutMs":2}]}
        score_path = self.root/"score.json"
        score_path.write_text(json.dumps(score))
        build_authored_project("RONDE 1: Peron.",self.art,self.root/"out",round_seconds=2,sound_plan=score_path)
        timeline=json.loads((self.root/"out/src/timeline.json").read_text())
        env=frame_envelope(self.root/"out/assets/audio/master_mix.wav",60,120)
        for key in timeline["authoredMotion"]["tracks"]["signal"]:
            f=key["frame"]
            self.assertLess(env[f-2], .001)
            self.assertGreater(max(env[f:f+2]), .05)

    def test_out_of_range_retimed_keyframe_and_still_whoosh_are_errors(self):
        frames = self.plan["tracks"]["object"]
        frames[-1]["frame"] = 120
        with self.assertRaisesRegex(ValueError, "timeline"):
            self.build()
        frames[-1]["frame"] = 91
        self.plan["sound"]["actions"][0]["segment"] = 1
        with self.assertRaisesRegex(ValueError, "movement"):
            self.build()
        self.assertFalse((self.root / "out").exists())

    def test_unknown_action_material_is_reported_at_build(self):
        self.plan["sound"]["actions"][1]["material"] = "liquid"
        with self.assertRaisesRegex(ValueError, "material"):
            self.build()

    def test_cubic_ease_allows_y_overshoot_with_a_valid_time_axis(self):
        ease = self.plan["tracks"]["object"][1]
        for controls in ([-.1, 0, .9, 1], [.1, 0, .9], [.1, float("inf"), .9, 1]):
            ease["ease"] = controls
            with self.subTest(controls=controls), self.assertRaisesRegex(ValueError, "easing"):
                self.build()
        ease["ease"] = [.16, 0, .34, 1.2]
        self.build()
        timeline = json.loads((self.root / "out/src/timeline.json").read_text())
        self.assertEqual(timeline["authoredMotion"]["tracks"]["object"][1]["ease"], ease["ease"])

    def test_review_motion_events_follow_the_visual_clock_with_a_silent_master(self):
        self.plan.pop("sound")
        event = {"id": "seat", "scene": "assembly", "frame": 32, "action": "Seat the plate",
                 "material": "ceramic", "intensity": .4, "sfx": "contact", "durationFrames": 8,
                 "contactFrame": 36, "layers": ["ceramic tap", "room tail"]}
        self.plan["events"] = [event]
        path = self.art / "motion-plan.json"
        path.write_text(json.dumps(self.plan))
        silence = self.art / "sound-plan.json"
        silence.write_text(json.dumps({"version": 1, "mode": "silent", "bedDb": None, "events": []}))
        result = self.root / "out"
        build_authored_project("RONDE 1: Seat the plate.", self.art, result,
                               round_seconds=2, sound_plan=silence)
        timeline = json.loads((result / "src/timeline.json").read_text())
        observed, = timeline["authoredMotion"]["events"]
        self.assertEqual((observed["frame"], observed["contactFrame"], observed["round"]), (32, 36, 1))
        self.assertAlmostEqual(observed["timestampSeconds"], 8/15)
        self.assertAlmostEqual(observed["contactSeconds"], .6)
        mix = json.loads((result / "assets/audio/mix_manifest.json").read_text())
        self.assertEqual((mix["mode"], mix["mixed"]), ("silent", []))

    def test_motion_event_rejects_invalid_frames_intensity_and_duplicates(self):
        event = {"id": "seat", "scene": "assembly", "frame": 112, "action": "Seat the plate",
                 "material": "ceramic", "intensity": .4, "sfx": "contact", "durationFrames": 8,
                 "contactFrame": 115, "layers": ["ceramic tap"]}
        for override in ({"contactFrame": 111}, {"frame": 113}, {"intensity": 1.2}, {"layers": []}):
            self.plan["events"] = [{**event, **override}]
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, "seat:"):
                self.build()
        self.plan["events"] = [event, event]
        with self.assertRaisesRegex(ValueError, "Duplicate.*seat"):
            self.build()

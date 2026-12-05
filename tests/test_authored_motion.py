import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from author_motion import build_authored_project


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools required")
class AuthoredMotionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.artwork = self.root / "artwork"
        self.artwork.mkdir()
        (self.artwork / "artwork.js").write_text("window.StudioArtwork = {paint() {}};", "utf-8")
        self.output = self.root / "compiled"

    def build(self, script="RONDE 1: The paper folds.", **options):
        return build_authored_project(script, self.artwork, self.output, **options)

    def test_authored_build_uses_neutral_timeline_and_preserves_artwork(self):
        build = self.build(round_seconds=1)
        timeline = json.loads((self.output / "src/timeline.json").read_text("utf-8"))
        self.assertEqual(build["visualQaRequired"], True)
        self.assertEqual(timeline["compositionMode"], "authored")
        self.assertEqual(timeline["totalFrames"], 60)
        self.assertEqual(timeline["scenes"][0]["wordTokens"], [])
        self.assertFalse((self.output / "src/visual_blueprint.json").exists())
        self.assertEqual((self.output / "artwork/artwork.js").read_bytes(),
                         (self.artwork / "artwork.js").read_bytes())

    def test_missing_source_and_invalid_asset_leave_output_unpublished(self):
        (self.artwork / "artwork.js").unlink()
        with self.assertRaisesRegex(ValueError, "artwork.js"):
            self.build()
        self.assertFalse(self.output.exists())
        (self.artwork / "artwork.js").write_text("window.StudioArtwork = {paint() {}};", "utf-8")
        (self.artwork / "assets").mkdir()
        (self.artwork / "assets/unknown.cmd").write_text("test data", "utf-8")
        with self.assertRaisesRegex(ValueError, "Unsupported artwork asset"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_procedural_script_keeps_incidental_scene_words_and_short_timelines(self):
        text = "The first scene begins.\nScene 2 explains the valve. " + "word " * 35
        self.build("RONDE 1: " + text, round_seconds=.5)
        timeline = json.loads((self.output / "src/timeline.json").read_text("utf-8"))
        self.assertEqual(len(timeline["scenes"]), 1)
        self.assertEqual(timeline["scenes"][0]["narration"], text.strip())
        self.assertEqual(timeline["scenes"][0]["wordTokens"], [])
        self.assertEqual(timeline["totalFrames"], 30)

    def test_supplied_voice_words_and_duration_are_retained(self):
        with wave.open(str(self.root / "sample.wav"), "wb") as audio:
            audio.setparams((1, 2, 16000, 16000, "NONE", "not compressed"))
            audio.writeframes(b"\x80\x10\x80\xf0" * 8000)
        manifest = self.root / "words.json"
        words = [{"word": "The", "start": .05, "end": .2},
                 {"word": "paper", "start": .2, "end": .45},
                 {"word": "folds.", "start": .45, "end": .9}]
        manifest.write_text(json.dumps({"scenes": [{"file": "sample.wav", "words": words}]}), "utf-8")
        self.build(audio_manifest=manifest)
        timeline = json.loads((self.output / "src/timeline.json").read_text("utf-8"))
        self.assertEqual(timeline["audioMode"], "narration")
        self.assertEqual(timeline["scenes"][0]["captionTiming"], "supplied")
        self.assertEqual([w["startFrame"] for w in timeline["scenes"][0]["wordTokens"]], [3, 12, 27])
        self.assertEqual([w["word"] for w in timeline["scenes"][0]["wordTokens"]], ["The", "paper", "folds."])
        self.assertEqual(timeline["totalFrames"], 60)
        self.output = self.root / "mismatch"
        words[1]["word"] = "card"
        manifest.write_text(json.dumps({"scenes": [{"file": "sample.wav", "words": words}]}), "utf-8")
        with self.assertRaisesRegex(ValueError, "match its script"):
            self.build(audio_manifest=manifest)
        self.assertFalse(self.output.exists())

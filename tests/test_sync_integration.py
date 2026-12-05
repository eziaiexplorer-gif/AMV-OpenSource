"""Regression coverage for the integration seams in the GitHub sync."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from author_motion import build_authored_project
from production_pipeline import produce_project
from project_output import project_output
from studio_typography import PROFILES, copy_typography_assets, font_assets
from test_sound_design import fixtures


def write_triangle_glb(path):
    vertices = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
    model = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}], "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "buffers": [{"byteLength": len(vertices)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(vertices)}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3,
                       "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]}],
    }
    metadata = json.dumps(model).encode()
    metadata += b" " * (-len(metadata) % 4)
    chunks = (struct.pack("<I4s", len(metadata), b"JSON") + metadata
              + struct.pack("<I4s", len(vertices), b"BIN\x00") + vertices)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks)


class LocalAssetsTests(unittest.TestCase):
    def test_removed_local_speech_configuration_cannot_silently_build(self):
        from mcp_server import PRODUCTION_PROPERTIES, handle_call_tool

        self.assertIn('audio_manifest', PRODUCTION_PROPERTIES)
        self.assertNotIn('suarabox', PRODUCTION_PROPERTIES)
        self.assertNotIn('suarabox', PRODUCTION_PROPERTIES['voiceover']['enum'])
        with self.assertRaisesRegex(ValueError, 'Unknown production option.*audio_manifest'):
            handle_call_tool('step1_fast_produce_scene', {'suarabox': {}, 'prompt_or_script': 'Satu ronde.'})

    def test_each_typography_profile_stages_its_font_and_license(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for profile in PROFILES:
                with self.subTest(profile=profile):
                    copy_typography_assets(root / profile, profile)
                    for _, name, _, _ in font_assets(profile):
                        fonts = root / profile / "assets/fonts"
                        self.assertEqual((fonts / (name + ".ttf")).read_bytes()[:4], b"\x00\x01\x00\x00")
                        self.assertIn("SIL OPEN FONT LICENSE Version 1.1",
                                      (fonts / (name + "-OFL.txt")).read_text(encoding="utf-8"))

    def test_failed_project_does_not_publish_and_can_be_retried(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "output"
            output.mkdir()
            with self.assertRaisesRegex(RuntimeError, "failure"):
                with project_output(output) as (staging, _):
                    (staging / "partial").write_text("unpublished")
                    raise RuntimeError("failure")
            self.assertEqual(list(output.iterdir()), [])
            with project_output(output) as (staging, _):
                (staging / "completed").write_text("ready")
            self.assertEqual(sorted(p.name for p in output.iterdir()), ["completed"])
            with self.assertRaisesRegex(ValueError, "new or empty"):
                with project_output(output):
                    self.fail("Existing project must remain untouched")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class SyncPipelineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def json_file(self, path):
        return json.loads(path.read_text(encoding="utf-8"))

    def test_cli_and_mcp_use_the_same_scene_routes_and_contextual_score(self):
        prompt = ("RONDE 1: Dokumenter jalur rempah tahun 1602.\n"
                  "RONDE 2: Muatan awal 24 unit dan muatan akhir 42 unit.")
        scene_plan = self.root / "scenes.json"
        scene_plan.write_text(json.dumps({"version": 1, "scenes": [{"round": 2, "style": "BENTO-07"}]}))
        _, sound = fixtures()
        sound_plan = self.root / "sound.json"
        sound_plan.write_text(json.dumps(sound))

        cli, mcp = (self.root / name for name in ("cli", "mcp"))
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/fast_produce.py"), "--prompt", prompt, "--style", "DOC-06",
             "--offline", "--round-seconds", "1", "--scene-plan", str(scene_plan), "--sound-plan", str(sound_plan),
             "--out-dir", str(cli)], cwd=ROOT, check=True, capture_output=True, text=True,
        )
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "step1_fast_produce_scene", "arguments": {
                    "prompt_or_script": prompt, "style_preset": "DOC-06", "offline": True,
                    "round_seconds": 1, "scene_plan": str(scene_plan), "sound_plan": str(sound_plan),
                    "out_dir": str(mcp),
                }}}
        response = subprocess.run(
            [sys.executable, str(ROOT / "scripts/mcp_server.py")], cwd=ROOT, input=json.dumps(call) + "\n",
            text=True, check=True, capture_output=True,
        )
        result = json.loads(response.stdout)["result"]
        self.assertFalse(result["isError"], result)
        for relative in ("src/timeline.json", "src/visual_blueprint.json", "assets/audio/master_mix.wav"):
            self.assertEqual((cli / relative).read_bytes(), (mcp / relative).read_bytes(), relative)
        blueprint = self.json_file(mcp / "src/visual_blueprint.json")
        self.assertEqual([s["renderStyle"] for s in blueprint["scenes"]], ["DOC-06", "BENTO-07"])
        manifest = self.json_file(mcp / "assets/audio/mix_manifest.json")
        cue, = manifest["mixed"]
        self.assertEqual((cue["id"], cue["resolvedFrame"], cue["onsetSample"]), ("quiet-tap", 32, 25600))

    def test_offline_custom_glb_is_staged_with_its_loader_and_dependencies(self):
        asset = self.root / "triangle.glb"
        write_triangle_glb(asset)
        output = self.root / "assembly"
        result = produce_project("Rakitan 3D.", output, model_glb=asset, offline=True, round_seconds=.5)
        self.assertEqual(result["styleDecision"]["selectedStyle"], "D2")
        timeline = self.json_file(output / "src/timeline.json")
        self.assertEqual((output / timeline["modelFile"]).read_bytes(), asset.read_bytes())
        vendor = output / "vendor/three"
        for dependency in ("build/three.module.js", "examples/jsm/loaders/GLTFLoader.js",
                           "examples/jsm/utils/BufferGeometryUtils.js", "LICENSE"):
            self.assertTrue((vendor / dependency).is_file(), dependency)

    def test_editable_reload_preserves_cast_and_contextual_audio(self):
        artwork = self.root / "artwork"
        artwork.mkdir()
        (artwork / "artwork.js").write_text("window.StudioArtwork = {paint() {}};", encoding="utf-8")
        world = {"version": 1, "locations": {"lab": {"desk": "wood"}},
                 "characters": {"cedar": {"coat": "amber"}},
                 "shots": [{"location": "lab", "actors": ["cedar"], "camera": [1, 1.2], "focus": [.6, .4]}] * 2}
        (artwork / "world.json").write_text(json.dumps(world), encoding="utf-8")
        (artwork / "sound-plan.json").write_text(json.dumps(fixtures()[1]), encoding="utf-8")
        script = "RONDE 1: Turn the dial.\nRONDE 2: The indicator lights up."
        first, second = (self.root / name for name in ("first", "reloaded"))
        build_authored_project(script, artwork, first, round_seconds=1)
        build_authored_project(script, first / "artwork", second, round_seconds=1)
        for output in (first, second):
            timeline = self.json_file(output / "src/timeline.json")
            self.assertEqual(timeline["authoredMotion"]["world"], world)
            manifest = self.json_file(output / "assets/audio/mix_manifest.json")
            self.assertTrue(manifest["mixed"])
            self.assertEqual(manifest["omitted"], [])
        self.assertEqual((first / "assets/audio/master_mix.wav").read_bytes(),
                         (second / "assets/audio/master_mix.wav").read_bytes())


if __name__ == "__main__":
    unittest.main()

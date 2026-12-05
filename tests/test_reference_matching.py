import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from mcp_server import handle_call_tool
from media_tools import run_media


class ReferenceBuildTests(unittest.TestCase):
    def test_core_contains_a_working_frame_pair_tool_and_its_font(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            install = work / "install"
            for name in ("tools/reference_frame_pairs.py", "scripts/studio_fonts/SpaceGrotesk.ttf"):
                destination = install / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((ROOT / name).read_bytes())
            clip = work / "reference.mp4"
            run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=160x90:d=1",
                       "-c:v", "libx264", "-threads", "1", str(clip)])
            beats = work / "beats.json"
            beats.write_text(json.dumps([{"label": "Opening", "reference": .12, "candidate": .32}]))
            out = work / "pairs.jpg"
            subprocess.run([sys.executable, "tools/reference_frame_pairs.py", "--reference", str(clip),
                            "--candidate", str(clip), "--beats", str(beats), "--out", str(out)],
                           cwd=install, check=True, capture_output=True)
            self.assertEqual(out.read_bytes()[:2], b"\xff\xd8")

    def test_reference_score_joins_the_edited_treatment_and_stays_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            private = Path(tmp)
            plate = private / "source.mp4"
            run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=160x90:d=1",
                       "-f", "lavfi", "-i", "sine=d=1", "-c:v", "libx264", "-threads", "1",
                       "-c:a", "aac", str(plate)])
            plan = private / "shots.json"
            plan.write_text(json.dumps({"version": 2, "treatments": [
                {"id": "hook", "mode": "smart-roto-hook", "start": 0, "end": .9,
                 "sourceQuote": "Lihat.", "reason": "Frame the spoken idea."}]}))
            score = private / "score.json"
            score.write_text(json.dumps({
                "version": 1, "reference_video": "source.mp4", "style": "Wide reveal",
                "beats": [{"label": "First landing", "reference": .32, "candidate": .20,
                           "treatment": "hook", "observations": {"motion_curve": "Fast attack, long settle."},
                           "adaptation": "Land as the speaker completes the phrase."},
                          {"label": "Last held frame", "reference": .99, "candidate": .8999,
                           "treatment": "hook", "observations": {"rhythm": "Hold through the release."},
                           "adaptation": "Keep the shape on the preceding shot."}]}))
            args = dict(input_video=str(plate), prompt_or_script="Lihat.", shot_plan=str(plan),
                        out_dir=str(private / "build"), reference_match=str(score), offline=True, tracking="none")
            result = handle_call_tool("step1_fast_produce_scene", args)
            self.assertIn("referenceReportPath", result)
            report = json.loads(Path(result["referenceReportPath"]).read_text())
            beat = report["beats"][0]
            self.assertEqual((beat["candidateFrame"], beat["requestedMode"], beat["effectiveMode"]),
                             (12, "smart-roto-hook", "clean"))
            self.assertTrue(beat["unmetPrerequisites"])
            self.assertIn("word_timing", report["unreviewedDimensions"])
            pairs = json.loads(Path(result["referencePairsPath"]).read_text())
            self.assertEqual(pairs, [
                {"reference": .32, "candidate": .2, "label": "First landing"},
                {"reference": .99, "candidate": 53 / 60, "label": "Last held frame"}])
            self.assertNotIn("Fast attack, long settle.", Path(result["htmlScenePath"]).read_text())
            self.assertNotIn("source.mp4", json.dumps(report))

            # A score authored against an older edit must not silently bind the next shot.
            stale = json.loads(score.read_text())
            stale["beats"][0]["candidate"] = .9
            score.write_text(json.dumps(stale))
            args["out_dir"] = str(private / "retimed")
            with self.assertRaisesRegex(ValueError, "outside treatment"):
                handle_call_tool("step1_fast_produce_scene", args)
            self.assertFalse((private / "retimed").exists())

    def test_brand_mcp_seeks_a_png_at_the_requested_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "sample.png"
            handle_call_tool("render_brand_motion", {
                "brief": str(ROOT / "examples/showcase/brand/relay-prism.json"), "out": str(image),
                "width": 320, "fps": 30, "frame": 40})
            data = image.read_bytes()
            self.assertEqual(data[:8], bytes.fromhex("89504e470d0a1a0a"))
            self.assertEqual(struct.unpack(">II", data[16:24]), (320, 180))

    def test_brand_mcp_accepts_a_verified_local_lockup_svg(self):
        template = ROOT / "examples/showcase/brand/relay-prism.json"
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp)
            logo = local / "isolated-mark.svg"
            mark = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M1 1H7V7H1Z"/></svg>'
            logo.write_bytes(mark)
            brief = json.loads(template.read_text())
            brief["motion"]["lockupAsset"] = hashlib.sha256(mark).hexdigest()
            brief_path = local / "brief.json"
            brief_path.write_text(json.dumps(brief))
            out = local / "lockup.png"
            handle_call_tool("render_brand_motion", {
                "brief": str(brief_path), "logo": str(logo), "out": str(out),
                "width": 320, "fps": 30, "frame": 340})
            self.assertEqual(struct.unpack(">II", out.read_bytes()[16:24]), (320, 180))

    def test_brand_mcp_returns_renderer_error_and_preserves_prior_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "previous.png"
            image.write_bytes(b"prior output")
            request = {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {
                "name": "render_brand_motion", "arguments": {
                    "brief": str(ROOT / "examples/showcase/brand/relay-prism.json"),
                    "out": str(image), "frame": 20000}}}
            server = subprocess.run([sys.executable, str(ROOT / "scripts/mcp_server.py")],
                                    input=json.dumps(request) + "\n", capture_output=True, text=True, check=True)
            response = json.loads(server.stdout)["result"]
            self.assertTrue(response["isError"])
            self.assertIn("Frame outside timeline", json.loads(response["content"][0]["text"])["error"])
            self.assertEqual(image.read_bytes(), b"prior output")

    def test_cli_rejects_score_without_an_authored_shot_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = subprocess.run([sys.executable, str(ROOT / "scripts/fast_produce.py"),
                                    "--reference-match", "score.json", "--out-dir", str(Path(tmp) / "build")],
                                   capture_output=True, text=True)
            self.assertNotEqual(build.returncode, 0)
            self.assertEqual(build.returncode, 1)
            self.assertIn("--shot-plan", json.loads(build.stderr)["error"])
            self.assertFalse((Path(tmp) / "build").exists())


if __name__ == "__main__":
    unittest.main()

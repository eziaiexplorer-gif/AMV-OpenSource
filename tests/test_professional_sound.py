import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class ProfessionalSoundTests(unittest.TestCase):
    def test_provenance_and_cache_fail_closed(self):
        from sound_library import asset_path
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "tap.wav"
            path.write_bytes(b"wrong")
            manifest = dict(id="tap", file="tap.wav", sha256="a" * 64)
            with self.assertRaisesRegex(ValueError, "provenance"):
                asset_path(root, manifest)
            manifest.update(license="CC0-1.0", licenseUrl="https://creativecommons.org/publicdomain/zero/1.0/",
                            originalUrl="https://example.org/source", evidenceUrl="https://example.org/license",
                            creator="Recorder", title="Tap", provider="Test", category="ui",
                            verification="original-source", kind="recorded", permissions=dict(use=True, modify=True),
                            durationSeconds=.3, sampleRate=48000, channels=1, attribution="Recorder",
                            modifications=[])
            with self.assertRaisesRegex(ValueError, "checksum"):
                asset_path(root, manifest)

    def test_earshot_outputs_require_pinned_generator_and_distinct_source_type(self):
        from sound_library import validate_provenance, EARSHOT_LICENSE
        asset = dict(id="gen-earshot-sweep", file="sweep.wav", sha256="b"*64,
                     license="EARSHOT-OUTPUT", licenseUrl=EARSHOT_LICENSE,
                     originalUrl=EARSHOT_LICENSE, evidenceUrl=EARSHOT_LICENSE, creator="AMV",
                     title="Sweep", provider="Earshot", category="sweep", verification="generator-output",
                     kind="earshot-generated", permissions=dict(use=True, modify=True),
                     durationSeconds=.3, sampleRate=48000, channels=1, attribution="Earshot",
                     modifications=[])
        with self.assertRaisesRegex(ValueError, "generator"):
            validate_provenance(asset)
        asset["generator"] = dict(version="1.0.0", revision="7a7f7c5c70d4a763a1eca4b3666af7c77e313f97",
                                  design="whoosh/fast", seed=1)
        validate_provenance(asset)
        with self.assertRaises(ValueError):
            validate_provenance(dict(asset, kind="recorded"))

    def test_director_uses_contact_frame_and_reports_unavailable_source(self):
        from professional_sound import direct
        timeline = dict(fps=60, totalFrames=120, scenes=[dict(round=1, startFrame=0, endFrame=120)])
        events = [dict(id="tap", action="impact", material="wood", startFrame=20, contactFrame=25)]
        plan = direct(timeline, events, [], "professional-sfx")
        self.assertEqual(plan["events"], [])
        self.assertEqual(plan["direction"][0]["frame"], 25)
        fallback = direct(timeline, events, [], "professional-sfx", fallback=True)
        self.assertEqual(fallback["events"][0]["startFrame"], 25)
        self.assertEqual(fallback["direction"][0]["source"], "legacy-procedural")


    def test_director_reuses_foot_plant_and_rates_material_over_proxy(self):
        from professional_sound import direct
        timeline = dict(fps=60, totalFrames=120, scenes=[dict(round=1, startFrame=0, endFrame=120)])
        clips = [
            dict(id="cajon", category="contact", tags=["wood", "footsteps", "proxy"], kind="local-recorded"),
            dict(id="sole-wood-a", category="footsteps", tags=["wood", "light"], kind="recorded"),
            dict(id="sole-wood-b", category="footsteps", tags=["wood", "light"], kind="recorded"),
            dict(id="sole-metal", category="footsteps", tags=["metal"], kind="recorded")
        ]
        for clip in clips:
            clip.update(durationSeconds=.4, file=f'{clip["id"]}.wav', license="CC0-1.0",
                        sha256="a"*64, attribution="Test")
        take = {"action":"Kaki menapak lantai kayu", "material":"kayu", "durationFrames":24}
        events = [
            dict(take, id="step-a", frame=10, contactFrame=12, weight=.3),
            dict(take, id="step-b", frame=36, contactFrame=38, weight=.3),
            dict(take, id="proposal", frame=80, contactFrame=83, evidence="proposed"),
        ]
        plan = direct(timeline, events, clips, "character-foley", quiet=[[43,70]])
        self.assertEqual([item.get("asset") for item in plan["direction"]], ["sole-wood-a","sole-wood-b",None])
        self.assertEqual(plan["events"][0]["startFrame"],12)
        self.assertEqual(plan["events"][1]["durationFrames"],5)
        self.assertEqual(plan["direction"][-1]["source"],"silence")
        self.assertEqual(plan["direction"][0]["ranking"][0]["asset"], "sole-wood-a")

    def test_context_changes_selection_without_asset_overrides(self):
        from professional_sound import direct
        timeline = dict(fps=60, totalFrames=100, scenes=[dict(round=1, startFrame=0, endFrame=100)])
        assets = [
            dict(id="soft-short", tags=["air","precision","soft"], durationSeconds=.24),
            dict(id="wide-heavy", tags=["air","cinematic","wide","heavy"], durationSeconds=.53)
        ]
        for asset in assets:
            asset.update(kind="recorded", category="sweep", file=asset["id"]+".wav",
                         license="CC0-1.0", sha256="a"*64, attribution="Test")
        event = dict(id="pass", action="object sweeps in", material="air", frame=24)
        self.assertEqual(direct(timeline,[event],assets,"premium-ui")["direction"][0]["asset"],"soft-short")
        self.assertEqual(direct(timeline,[event],assets,"cinematic")["direction"][0]["asset"],"wide-heavy")

    def test_recorded_score_builds_through_cli_and_mcp(self):
        import subprocess
        import wave
        from mcp_server import handle_call_tool
        from sound_library import read_library
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            from array import array
            from hashlib import sha256
            from sound_design import pcm
            from sound_library import LICENSES
            work = Path(directory)
            sample = work / "tap.wav"
            pcm(sample, array("f", [0.2] * 12000))
            manifest = work / "library.json"
            manifest.write_text(json.dumps({"version": 1, "assets": [{
                "id": "test-tap", "title": "Synthetic tap", "category": "press",
                "kind": "local-recorded", "provider": "test", "creator": "AMV",
                "attribution": "Original test fixture", "file": sample.name,
                "sha256": sha256(sample.read_bytes()).hexdigest(),
                "verification": "original-source", "originalUrl": "https://example.org/sound",
                "evidenceUrl": "https://example.org/license", "durationSeconds": .25,
                "sampleRate": 48000, "channels": 1, "modifications": [],
                "license": "CC0-1.0", "licenseUrl": LICENSES["CC0-1.0"],
                "permissions": {"use": True, "modify": True},
            }]}))
            _, assets = read_library(manifest)
            self.assertEqual(assets[0]["id"], "test-tap")
            events = work / "events.json"
            events.write_text(json.dumps({"version": 1, "events": [
                {"id": "tap", "role": "press", "frame": 14, "contactFrame": 15,
                 "durationFrames": 10, "pan": .8, "asset": "test-tap"}
            ]}))
            subprocess.run(
                [sys.executable, str(root / "scripts/fast_produce.py"), "--prompt", "Close the latch.",
                 "--round-seconds", "1", "--offline", "--out-dir", str(work/"cli"),
                 "--audio-profile", "premium-ui", "--sound-library", str(manifest), "--sound-events", str(events)],
                cwd=root, check=True, capture_output=True,
            )
            handle_call_tool("step1_fast_produce_scene", dict(prompt_or_script="Close the latch.",
                out_dir=str(work/"mcp"), round_seconds=1, offline=True, audio_profile="premium-ui",
                sound_library=str(manifest), sound_events=str(events)))
            for name in ("cli", "mcp"):
                audio = work/name/"assets/audio"
                score = json.loads((audio/"mix_manifest.json").read_text())
                self.assertEqual((score["mixed"][0]["onsetSample"], score["channels"]), (12000, 2))
                self.assertEqual(score["direction"][0]["source"], "local-recorded")
                with wave.open(str(audio/"sfx_off.wav")) as waveform:
                    self.assertEqual(set(waveform.readframes(waveform.getnframes())), {0})
            self.assertEqual((work/"cli/assets/audio/master_mix.wav").read_bytes(),
                             (work/"mcp/assets/audio/master_mix.wav").read_bytes())

    def test_talking_head_skips_unverified_gesture_and_uses_compiled_trigger(self):
        from professional_sound import talking_head_events
        timeline = dict(fps=60, talkingHead={"shotPlan": {
            "cues": [{"id":"contact", "enabled":True, "startFrame":10, "endFrame":90}],
            "gestureBindings": [
                {"cueId":"contact", "enabled":False},
                {"cueId":"contact", "enabled":True, "event":{"onset":.3}, "triggerFrame":21,
                 "pinnedAnchor":[.69,.4]}]
        }})
        event, = talking_head_events(timeline)
        self.assertEqual(event["frame"], 21)
        self.assertAlmostEqual(event["pan"], .19)

    def test_remux_keeps_video_packets_and_frame_clock(self):
        from array import array
        import math
        import subprocess
        from sound_design import pcm
        from sound_remux import remux, picture
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, wav, target = (root / name for name in ("source.mp4", "mix.wav", "compare.mp4"))
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=128x72:r=30:d=1",
                            "-c:v", "libx264", "-threads", "1", str(source)], check=True)
            pcm(wav, array("f", (math.sin(i / 27) * .2 for i in range(48000))))
            remux(source, wav, target)
            self.assertEqual(picture(source), picture(target))
            self.assertEqual(picture(target)["frames"], 30)
            with self.assertRaisesRegex(ValueError, "already exists"):
                remux(source, wav, target)

    def test_openverse_filters_and_never_approves_search_result(self):
        from sound_library import discover
        from io import BytesIO
        body = json.dumps({"results": [
            {"id": "a", "title": "Glass tap", "license": "cc0", "license_version": "1.0",
             "duration": 355, "category": ["sound_effect"], "url": "https://example.org/tap.wav"},
            {"id": "b", "title": "Glass", "license": "by-nc", "duration": 500}
        ]}).encode()
        with patch("sound_library.urlopen", return_value=BytesIO(body)) as fetch:
            results = discover("glass", seconds=1)
        self.assertEqual([item["id"] for item in results], ["a"])
        self.assertFalse(results[0]["approved"])
        self.assertIn("/v1/audio/", fetch.call_args.args[0].full_url)


if __name__ == "__main__":
    unittest.main()

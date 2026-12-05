"""Contracts for staging composed foreground cutaways."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from author_motion import build_authored_project
from talking_head_shots import load_shot_plan


class ProductionIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        art = self.root / "art"
        art.mkdir()
        (art / "artwork.js").write_text("window.StudioArtwork = { paint() {} };")
        build_authored_project("RONDE 1: Makna potongan.", art, self.root / "child", round_seconds=1)
        self.timeline = dict(fps=30, totalFrames=90, offline=True,
                             scenes=[dict(narration="Makna potongan.")])
        self.shot = dict(project="child", layout="cutaway", offset=.25, start=.5, end=1,
                         topic="Potongan", sourceQuote="Makna potongan", rights="Local fixture",
                         reason="Show a distinct project clock.")

    def compile(self, *shots, extra=None):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps(dict(version=2, broll=shots, **(extra or {}))))
        return load_shot_plan(plan, self.root / "parent", self.timeline)

    def test_authored_cutaway_uses_child_clock_and_shares_only_one_staged_copy(self):
        result = self.compile(self.shot, {**self.shot,"start":1.5,"end":2})
        a,b = result["broll"]
        self.assertEqual(a["project"],b["project"])
        self.assertEqual(a["project"]["fps"],60)
        self.assertEqual(a["offsetFrame"],8)
        self.assertTrue((self.root/"parent"/a["project"]["file"]).is_file())
        self.assertFalse((self.root/"parent"/a["project"]["file"]).parent.joinpath("assets/audio").exists())

    def test_invalid_window_layer_and_ambiguous_source_fail_before_render(self):
        for update, error in ((dict(end=2), "outside"), (dict(layout="pip", aperture_ms=100), "aperture"),
                              (dict(file="ambiguous.mp4"), "one source")):
            with self.subTest(update=update), self.assertRaisesRegex(ValueError,error):
                self.compile({**self.shot,**update})

    def test_authored_background_requires_reviewed_matte_and_inset_does_not(self):
        background = {**self.shot, "layout":"background"}
        self.assertFalse(self.compile(background)["broll"][0]["enabled"])
        fallback = self.compile({**background, "depth_fallback":"pip"})["broll"][0]
        self.assertEqual((fallback["requestedLayout"],fallback["layout"],fallback["enabled"]), ("background","pip",True))
        self.assertIn("mask", fallback["fallbackReason"])
        self.timeline["sourceVideo"] = {"foregroundMask":"private.webm"}
        disabled = self.compile({**background, "sound_gain":.2}, extra={"depth_review":[]})
        self.assertFalse(disabled["broll"][0]["enabled"])
        self.assertEqual(disabled["sfx"], [])
        self.assertTrue(self.compile(background)["broll"][0]["enabled"])
        self.assertTrue(self.compile({**self.shot, "layout":"pip"})["broll"][0]["enabled"])

    def test_subject_exit_requires_background_and_leaves_fallback_intact(self):
        shot = {**self.shot, "layout": "background", "subject_exit_ms": 200, "subject_exit_y": .53}
        fallback = self.compile({**shot, "depth_fallback": "pip"})["broll"][0]
        self.assertNotIn("subjectExitFrames", fallback)
        self.timeline["sourceVideo"] = {"foregroundMask": "private.webm"}
        result = self.compile(shot)["broll"][0]
        self.assertEqual((result["subjectExitFrames"], result["subjectExitY"]), (6, .53))
        for update in (dict(layout="pip"), dict(subject_exit_ms=800), dict(subject_exit_y=-.1)):
            with self.subTest(update=update), self.assertRaisesRegex(ValueError, "subject exit"):
                self.compile({**shot, **update})

    def test_project_depth_must_fit_real_bounded_mask_coverage(self):
        self.timeline["sourceVideo"] = {"foregroundMask":"private.webm",
            "foregroundMaskInfo":{"fps":30,"frames":15,"sourceStartFrame":15}}
        background={**self.shot,"layout":"background"}
        self.assertTrue(self.compile(background)["broll"][0]["enabled"])
        missing=self.compile({**background,"start":.4})["broll"][0]
        self.assertFalse(missing["enabled"])
        self.assertIn("coverage", missing["unmetPrerequisites"][0])

    def test_external_dependencies_are_disallowed_for_embedded_authored_content(self):
        self.timeline["offline"] = False
        with self.assertRaisesRegex(ValueError,"offline"):
            self.compile(self.shot)

    def test_whole_stage_cutaway_rejects_overlapping_visual_cue(self):
        asset = dict(id="explain",kind="native",template_id="process",params=dict(steps=["Local"]),
                     provenance="Authored fixture",rights="Fixture use")
        cue = dict(id="overlay",asset_id="explain",start=.4,end=.75,layer="front",placement="lower",
                   motion="hold",sourceQuote="Makna potongan",reason="A conflicting foreground graphic.")
        with self.assertRaisesRegex(ValueError,"cannot overlap"):
            self.compile(self.shot,extra=dict(assets=[asset],cues=[cue]))

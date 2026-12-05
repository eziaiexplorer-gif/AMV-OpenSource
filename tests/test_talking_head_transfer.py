"""Regressions for the reusable director's measured crop and choice of artwork."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from editorial_drawing import drawing
from talking_head_art import process_art, sequence_art, spoken_visual
from talking_head_camera import crop_size, editorial_camera, subject_crop
from talking_head_styles import pick_library_cutaway

STAGE = dict(width=1080,height=1920,left=80,right=80,top=160,bottom=380)


class ReusableTalkingHeadTests(unittest.TestCase):
    def setUp(self):
        self.source = dict(width=1080,height=1920)
        self.samples = [
            dict(time=f/60,head={"box":[.46,.43,.11,.10]},
                 torso={"shoulderY":.57,"hipY":.80},hands=[])
            for f in range(240)]
        for sample in self.samples[90:140]:
            sample["hands"] = [dict(gesture="POINT_UP",indexTip=[.78,.41],palm=[.74,.46],wrist=[.74,.49]),
                               dict(gesture="POINT_UP",indexTip=[.23,.39],palm=[.25,.47],wrist=[.27,.49])]

    def test_cropped_base_and_temporary_point_share_upper_torso(self):
        timeline = dict(fps=60,totalFrames=240,sourceVideo=self.source,safeZones=STAGE,
                        tracking=dict(frames=self.samples))
        report = dict(cutFrames=[],beats=[])
        shot = editorial_camera(timeline, report, "TH-03", [(90,140)])[0]
        fitted, kind, bottom = subject_crop(STAGE,self.source,self.samples)
        self.assertEqual(kind,"tracked-shoulders-hips")
        self.assertLess(bottom,.79)
        self.assertGreater(fitted["scale"],1.9)
        keys = {round(k["at"]*60):k for k in shot["keyframes"]}
        self.assertEqual(keys[90],dict(keys[140],at=90/60))
        self.assertLess(keys[90]["scale"],keys[0]["scale"])
        self.assertEqual(keys[240]["scale"],keys[0]["scale"])
        width,height = crop_size(STAGE,self.source,keys[90]["scale"])
        left = keys[90]["anchor"][0]*(1-width)
        self.assertLess(left,.23)
        self.assertGreater(left+width,.78)
        self.assertLess(keys[90]["anchor"][1]*(1-height)+height,.80)

    def test_missing_data_preserves_contain_and_override_is_possible(self):
        timeline = dict(fps=60,totalFrames=240,sourceVideo=self.source,safeZones=STAGE,
                        tracking=dict(frames=[{"time":0,"head":None,"hands":[]}]))
        report = dict(cutFrames=[120],beats=[])
        shots = editorial_camera(timeline,report,"TH-05")
        self.assertEqual(len(shots),2)
        self.assertTrue(all(k["openness"]==1 for shot in shots for k in shot["keyframes"]))
        self.assertTrue(all(row["basis"]=="unverified-contain" for row in report["framing"]))

    def test_seated_pose_excludes_the_pelvis_from_the_base_crop(self):
        for sample in self.samples:
            sample.update(head={"box":[.4,.53,.14,.08]},
                          torso={"shoulderY":.67,"hipY":.87,"seated":True})
        _, evidence, bottom = subject_crop(STAGE, self.source, self.samples)
        self.assertEqual(evidence, "tracked-seated-torso")
        self.assertLess(bottom, .80)

    def test_hands_stay_wide_until_a_cut_at_gesture_release(self):
        timeline = dict(fps=60,totalFrames=240,sourceVideo=self.source,safeZones=STAGE,
                        tracking=dict(frames=self.samples))
        report = dict(cutFrames=[140], beats=[])
        before, after = editorial_camera(timeline, report, "TH-05", [(90,140)])
        self.assertLess(before["keyframes"][-1]["scale"], before["keyframes"][0]["scale"])
        self.assertEqual(after["keyframes"][0]["scale"], before["keyframes"][0]["scale"])

    def test_native_templates_need_spoken_action_and_result(self):
        self.assertIsNone(spoken_visual("Aku cuma buka video."))
        self.assertIsNone(spoken_visual("Jangan potong klip satu per satu."))
        instruction = spoken_visual("AI menulis kode React.", "Berikan instruksi.")
        self.assertEqual(instruction,("instruction-result",["Perintah","Kode React"]))
        seq = spoken_visual("Memotong klip satu per satu.")
        self.assertEqual(seq[0],"clip-sequence")
        for art in (sequence_art("a",1080,1920,seq[1],"editorial"),
                    process_art("b",instruction[1],instruction[0],"explainer")):
            self.assertGreater(len(drawing(art["params"])["layers"]),4)

    def test_library_cutaway_requires_a_unique_grounded_example_and_stays_before_cut(self):
        beat = dict(startFrame=0,endFrame=180,sourceQuote="Misalnya, lihat roda gigi bergerak.",
                    editorialCandidate="b-roll")
        asset = dict(file="gears.mp4",topic="roda gigi",match=["roda gigi"],duration=2,rights="Owner approved")
        report = dict(beats=[beat],cutFrames=[90])
        chosen = pick_library_cutaway([asset],report,60)
        self.assertEqual(chosen[0]["end"],1.5)
        self.assertEqual(chosen[0]["file"],"gears.mp4")
        self.assertEqual(pick_library_cutaway([asset,dict(asset,file="other.mp4")],report,60),[])
        beat["editorialCandidate"] = "speaker"
        self.assertEqual(pick_library_cutaway([asset],report,60),[])

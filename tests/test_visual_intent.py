import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from auto_corrector import normalize_input_to_timeline
from semantic_visual_architect import build_semantic_blueprint
from timeline_tools import retime_estimated
from scene_plan import resolve_design

class VisualIntentTests(unittest.TestCase):
    def test_grounded_steps_store_real_word_frames(self):
        tl = normalize_input_to_timeline("RONDE 1: Roast the beans, grind them, then brew.", "DOC-06")
        retime_estimated(tl, [3])
        tl["scenePlan"] = {"version": 2, "scenes": [
            {"round": 1, "style": "DOC-06", "intent": "sequence", "beats": ["Roast", "grind", "brew"]}]}
        bp = build_semantic_blueprint(tl, "DOC-06")["scenes"][0]
        self.assertEqual(bp["renderTreatment"], "spoken-sequence")
        self.assertEqual([b["frame"] for b in bp["renderDesign"]["beats"]],
                         [w["startFrame"] for w in tl["scenes"][0]["wordTokens"] if w["word"].strip(".,") in ("Roast","grind","brew")])

    def test_compare_requires_units_and_grounded_labels(self):
        tl = normalize_input_to_timeline("RONDE 1: Before 24 kg and after 36 seconds.", "BENTO-07")
        tl["scenePlan"] = {"version": 2, "scenes": [
            {"round": 1, "style": "BENTO-07", "intent": "compare", "beats": ["Before", "after"]}]}
        bp = build_semantic_blueprint(tl, "BENTO-07")
        self.assertEqual(bp["scenes"][0]["renderTreatment"], "feature-grid")
        self.assertIn("Round 1", bp["scenePlanWarnings"][0])

    def test_metric_labels_do_not_borrow_values_from_another_sentence(self):
        tl = normalize_input_to_timeline("RONDE 1: First attempt took a while. The timeout lasted 3 seconds.", "BENTO-07")
        tl["scenePlan"] = {"version": 2, "scenes": [
            {"round": 1, "style": "BENTO-07", "intent": "focus", "beats": ["First attempt"]}]}
        bp = build_semantic_blueprint(tl, "BENTO-07")
        self.assertEqual(bp["scenes"][0]["renderTreatment"], "feature-grid")
        self.assertIn("same sentence", bp["scenePlanWarnings"][0])

    def test_preserves_numeric_sign_and_leading_decimal(self):
        entry = {"style": "BENTO-07", "intent": "focus", "beats": ["Gap"]}
        scene = {"wordTokens": [{"word": key, "startFrame": i * 6}
                                for i, key in enumerate(("Gap", "is", "5", "seconds."))]}
        for raw in ("-5 seconds", ".5 seconds", "$5 seconds"):
            treatment, _, _ = resolve_design(scene, entry, [{"unit": "seconds", "raw": raw}])
            self.assertEqual(treatment, "feature-grid")
        treatment, design, _ = resolve_design(scene, entry, [{"unit": "seconds", "raw": "5 seconds"}])
        self.assertEqual(treatment, "spoken-metric")
        self.assertEqual(design["beats"][0]["frame"], 12)

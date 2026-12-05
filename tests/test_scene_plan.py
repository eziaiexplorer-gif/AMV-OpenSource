import copy
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from auto_corrector import normalize_input_to_timeline
from semantic_visual_architect import build_semantic_blueprint
from timeline_tools import retime_estimated


class ScenePlanTests(unittest.TestCase):
    def setUp(self):
        self.timeline = normalize_input_to_timeline(
            "RONDE 1: Dokumenter jalur rempah tahun 1602.\n"
            "RONDE 2: Muatan awal 24 unit dan muatan akhir 42 unit.",
            "DOC-06",
        )
        retime_estimated(self.timeline, [2.4, 2.6])
        self.timeline["scenePlan"] = {"version": 1, "scenes": [{"round": 2, "style": "BENTO-07"}]}

    def test_overrides_dispatch_two_layouts_without_touching_the_timeline(self):
        original = copy.deepcopy(self.timeline)
        blueprint = build_semantic_blueprint(self.timeline, "DOC-06")
        self.assertEqual(self.timeline, original)
        first, second = blueprint["scenes"]
        self.assertEqual((first["renderStyle"], first["renderTreatment"]), ("DOC-06", "documentary-map"))
        self.assertEqual((second["renderStyle"], second["renderTreatment"]), ("BENTO-07", "bar-chart"))
        self.assertEqual(second["visualPlan"]["style"], "BENTO-07")
        self.assertEqual([m["value"] for m in second["detectedMetrics"]], [24, 42])
        self.assertEqual([(s["startFrame"], s["endFrame"]) for s in blueprint["scenes"]], [(0, 144), (144, 300)])

    def test_rebuilding_from_a_changed_override_keeps_source_data_and_timing(self):
        original = build_semantic_blueprint(self.timeline, "DOC-06")
        self.timeline["scenePlan"]["scenes"][0]["style"] = "DOC-06"
        rebuilt = build_semantic_blueprint(self.timeline, "DOC-06")
        first, second = rebuilt["scenes"]
        self.assertEqual(original["scenes"][0], first)
        self.assertEqual((second["renderStyle"], second["renderTreatment"]), ("DOC-06", "documentary-map"))
        self.assertEqual(original["scenes"][1]["detectedMetrics"], second["detectedMetrics"])
        self.assertEqual((second["startFrame"], second["endFrame"]), (144, 300))

    def test_chart_fallback_is_reported_instead_of_comparing_different_units(self):
        for text in ("Waktu 3 jam dan perjalanan 20 km.", "Muatan awal 24 peti dan armada 42 kapal."):
            with self.subTest(text=text):
                self.timeline["scenes"][1]["narration"] = text
                blueprint = build_semantic_blueprint(self.timeline, "DOC-06")
                self.assertEqual(blueprint["scenes"][1]["renderTreatment"], "feature-grid")
                self.assertIn("Round 2", blueprint["scenePlanWarnings"][0])

    def test_unsupported_overrides_and_unknown_fields_are_rejected(self):
        for item in (
            {"round": 2, "style": "D2"},
            {"round": 9, "style": "DOC-06"},
            {"round": True, "style": "DOC-06"},
            {"round": 2, "style": "DOC-06", "cameraPath": "orbit"},
        ):
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, "Scene plan"):
                self.timeline["scenePlan"]["scenes"] = [item]
                build_semantic_blueprint(self.timeline, "DOC-06")
        self.timeline["scenePlan"]["scenes"] = [{"round": 2, "style": "DOC-06"}] * 2
        with self.assertRaisesRegex(ValueError, "Scene plan"):
            build_semantic_blueprint(self.timeline, "DOC-06")

    def test_missing_plan_keeps_the_legacy_blueprint(self):
        del self.timeline["scenePlan"]
        blueprint = build_semantic_blueprint(self.timeline, "DOC-06")
        self.assertTrue(all("renderStyle" not in scene for scene in blueprint["scenes"]))
        self.assertEqual(blueprint["archetype"]["id"], "DOC-06")


if __name__ == "__main__":
    unittest.main()

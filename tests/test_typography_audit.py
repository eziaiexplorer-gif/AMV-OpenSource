import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from auto_corrector import audit_and_autocorrect_html, normalize_input_to_timeline
from fast_produce import generate_atelier_html
from semantic_visual_architect import build_semantic_blueprint


class TypographyAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="amv-audit-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.timeline = normalize_input_to_timeline(
            "Energi surya untuk kebutuhan listrik.", aspect_ratio="16:9", target_rounds=1
        )
        self.timeline_path = self.root / "timeline.json"
        self.timeline_path.write_text(json.dumps(self.timeline), encoding="utf-8")
        self.html_path = self.root / "index.html"
        self.html = generate_atelier_html(
            self.timeline, build_semantic_blueprint(self.timeline), offline=True
        )
        audio = self.root / self.timeline["masterAudioFile"]
        audio.parent.mkdir(parents=True)
        with wave.open(str(audio), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(44100)
            wav.writeframes(b"\0\0" * 4410)

    def audit(self, html):
        self.html_path.write_text(html, encoding="utf-8")
        return audit_and_autocorrect_html(self.html_path, self.timeline_path)

    def test_generated_metadata_does_not_trigger_false_font_failure(self):
        self.assertIn("forbidArial", self.html)
        result = self.audit(self.html)
        self.assertEqual(result["status"], "PASSED", result)
        self.assertEqual(result["fixesApplied"], [])

    def test_actual_arial_font_is_still_corrected(self):
        result = self.audit(self.html.replace("</style>", "body {font-family: Arial;} </style>"))
        self.assertEqual(result["status"], "PASSED", result)
        self.assertTrue(any("Replaced dated font" in fix for fix in result["fixesApplied"]))
        self.assertIsNone(re.search(r"\bArial\b", self.html_path.read_text(), re.IGNORECASE))

    def test_missing_curated_fonts_still_fail(self):
        result = self.audit(self.html.replace("Bricolage Grotesque", "system-ui").replace("Plus Jakarta Sans", "system-ui"))
        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["checks"]["3_openSourceTypographyNoArial"]["passed"])


if __name__ == "__main__":
    unittest.main()

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import fast_produce
import mcp_server
from auto_corrector import normalize_input_to_timeline
from semantic_visual_architect import build_semantic_blueprint, extract_metrics_and_numbers


BRIEFS = (
    ("Cutaway alat", "Perbandingan air fryer vs oven. Bongkar elemen pemanas.", "VS-01", "VS-01"),
    ("Kendaraan EN", "A delivery van follows a rain-soaked road at dawn, low tracking camera.", "VS-01", "VS-01"),
    ("Mekanisme", "Tiga tahap inspeksi komponen, pegas, lalu piston bergerak.", "PAN-04", "PAN-04"),
    ("Sejarah", "Dokumenter sejarah jalur rempah pada tahun 1602.", "DOC-06", "DOC-06"),
    ("Psikologi", "Psikologi konsumen, seorang anak menahan tangis di ruang tunggu.", "ISO-02", "ISO-02"),
    ("Kota", "Kota isometrik, gedung dibangun dan sore beralih malam.", "SIM-09", "SIM-09"),
    ("Data", "Statistik data pesanan naik 18%, lalu turun 6%.", "BENTO-07", "BENTO-07"),
    ("Aplikasi", "Aplikasi mobile: playhead bergerak, jeda dihapus, caption bergeser.", "BENTO-07", "BENTO-07"),
    ("Logo EN", "Mosaic pieces click together into a wordmark reveal on cream.", "VS-01", "D1"),
    ("Karakter EN", "A stickman runs and jumps, gasps, then smiles.", "D7", "D7"),
    ("Partikel", "Partikel bereaksi pada gelombang dan ketukan musik.", "SHADER-10", "D4"),
    ("Talking head", "Talking head dengan caption, b-roll, kamera zoom, dan roto.", "TH-05", "VS-01"),
    ("Sinonim EN", "Chronicle the rise of the Roman empire with archival route maps.", "VS-01", "DOC-06"),
    ("Substring", "Nilai ulang hasil pengujian warna.", "VS-01", "VS-01"),
    ("Konflik", "Kota dengan simulasi shader gelombang; warga bangun gedung.", "SIM-09", "SIM-09"),
    ("Tie", "Harga aplikasi.", "ISO-02", "VS-01"),
    ("TH salah arah", "Kamera melacak motor di jalan.", "TH-05", "VS-01"),
    ("Karakter ID", "Animasi karakter 2D: ia melambai dan tersenyum.", "D8", "D8"),
    ("Whitespace", "  ", "VS-01", "VS-01"),
)


class MetricTests(unittest.TestCase):
    def test_english_and_indonesian_precision(self):
        for text, expected, label, suffix in (
            ("US orders 1,250 units", 1250, "US orders", " units"),
            ("US revenue 1,234.56", 1234.56, "US revenue", ""),
            ("Rp 1.250", 1250, "Nilai", ""),
            ("6,5 persen", 6.5, "Nilai", "%"),
            ("Demand \u22121,250.25 units", -1250.25, "Demand", " units"),
            ("Revenue $1,250.50", 1250.5, "Revenue", ""),
            ("Durasi 10 menit dan biaya Rp 1.500.000.", 10, "Durasi", " menit"),
        ):
            with self.subTest(text=text):
                metric = extract_metrics_and_numbers(text)[0]
                self.assertEqual((metric["value"], metric["label"], metric["suffix"]), (expected, label, suffix))
                self.assertIn(metric["raw"], text)
        self.assertEqual([m["value"] for m in extract_metrics_and_numbers("A 30% dan B 25%.")], [30, 25])

    def test_version_dates_and_unrelated_measure_prefix(self):
        for text in ("Release 1.2.3", "Versi v2.0.1", "Ditandatangani 2026-11-23 atau 23/11/2026.",
                     "Year 1602 and tahun 2020.", "Approved 23.11.2026.", "Periode 2010–2020.",
                     "Signed November 23, 2026 and 23 November 2026."):
            with self.subTest(text=text):
                self.assertEqual(extract_metrics_and_numbers(text), [])

    def test_ambiguous_values_are_reported_and_explicit_locale_resolves(self):
        warnings = []
        self.assertEqual(extract_metrics_and_numbers("1,250", warnings=warnings), [])
        self.assertIn("1,250", warnings[0])
        self.assertEqual(extract_metrics_and_numbers("- -2", warnings=warnings), [])
        self.assertIn("one sign", warnings[1])
        self.assertEqual(extract_metrics_and_numbers("1,250", locale="en")[0]["value"], 1250)
        self.assertEqual(extract_metrics_and_numbers("1,250", locale="id")[0]["value"], 1.25)

    def test_source_labels_suffix_currency_and_ranges(self):
        tl = normalize_input_to_timeline("US orders 1,250 units", "VS-01")
        metrics = build_semantic_blueprint(tl, "VS-01")["scenes"][0]["detectedMetrics"]
        self.assertEqual((metrics[0]["label"], metrics[0]["sourceLabel"]), ("US orders", "US orders"))
        metric = extract_metrics_and_numbers("Revenue 1,000 USD")[0]
        self.assertEqual((metric["value"], metric["suffix"], metric["unit"]), (1000, " USD", "currency:USD"))
        metric = extract_metrics_and_numbers("Harga 1.250 IDR")[0]
        self.assertEqual((metric["value"], metric["suffix"]), (1250, " IDR"))
        self.assertEqual([m["value"] for m in extract_metrics_and_numbers("$1,000 - $2,000")], [1000, 2000])
        self.assertEqual(extract_metrics_and_numbers("Rate .5%")[0]["value"], .5)
        self.assertEqual(extract_metrics_and_numbers("Duration 2026 years")[0]["value"], 2026)
        self.assertEqual(extract_metrics_and_numbers("Logged 2026-11-23T10:30:00Z."), [])

    def test_blueprint_and_runtime_use_the_same_metric(self):
        tl = normalize_input_to_timeline("RONDE 1: US revenue 1,234.56. Nilai 6,5 persen.", "VS-01")
        blueprint = build_semantic_blueprint(tl, "VS-01")
        metrics = blueprint["scenes"][0]["detectedMetrics"]
        self.assertEqual([(m["value"], m["locale"]) for m in metrics], [(1234.56, "en-US"), (6.5, "id-ID")])
        script = r"""
global.window = global;
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const elements = {'style-widget': {style: {}}, 'label-a': {}, 'label-b': {}};
for (const key of ['val-a', 'val-b']) elements[key] = {dataset: {}, closest: () => null};
global.document = {getElementById: id => elements[id]};
for (const file of ['smooth_physics_engine.js', 'scene_runtime.js']) {
    vm.runInThisContext(readFileSync('scripts/' + file, 'utf8'));
}
const metrics = JSON.parse(readFileSync(0, 'utf8'));
StudioSceneRuntime.updateMetrics({startFrame: 0, endFrame: 60}, {detectedMetrics: metrics}, 59);
process.stdout.write(JSON.stringify(['a', 'b'].map(key => [
    elements['label-' + key].textContent, elements['val-' + key].textContent,
    elements['val-' + key].dataset.metricSource
])));
"""
        result = subprocess.run(["node", "-e", script], input=json.dumps(metrics), text=True,
                                capture_output=True, check=True, cwd=SCRIPTS.parent)
        self.assertEqual(json.loads(result.stdout), [
            ["US revenue", "1,234.56", "1,234.56"], ["Nilai", "6,5%", "6,5 persen"],
        ])


class RouterTests(unittest.TestCase):
    def test_audit_fixtures(self):
        from semantic_visual_architect import resolve_style
        for name, text, _, expected in BRIEFS:
            with self.subTest(name=name):
                style, decision = resolve_style(text, " AUTO ")
                self.assertEqual(style["id"], expected)
                self.assertEqual(decision["mode"], "auto")
                self.assertTrue(decision["reason"])
        _, tie = resolve_style("Harga aplikasi.")
        self.assertEqual(set(tie["alternatives"]), {"ISO-02", "BENTO-07"})
        self.assertTrue(tie["fallback"])
        _, road = resolve_style(BRIEFS[1][1])
        self.assertTrue(road["unmetPrerequisites"])

    def test_supported_effects_and_prerequisites(self):
        from semantic_visual_architect import resolve_style
        recipes = {
            "SVG product launch": "D1", "Exploded view of a coffee dripper": "D2",
            "Prisma GLSL": "D3", "Beat-reactive particles": "D4",
            "Annotated diagram with a formula": "D5", "Simulasi tumbukan piksel": "D6",
        }
        for text, expected in recipes.items():
            with self.subTest(text=text):
                self.assertEqual(resolve_style(text)[0]["id"], expected)
        self.assertEqual(resolve_style("Model produk", model_glb=True)[0]["id"], "D2")
        self.assertEqual(resolve_style("A speaker", input_video=True)[0]["id"], "TH-05")
        for text, requested in (("Talking head", "bad-style"), ("A speaker", "VS-01")):
            with self.assertRaises(ValueError):
                resolve_style(text, requested, input_video=True)
        _, missing = resolve_style("Exploded view of a coffee dripper", unavailable={"D2": ["three"]})
        self.assertTrue(missing["fallback"])
        self.assertIn("three", " ".join(missing["unmetPrerequisites"]))
        self.assertEqual(resolve_style("Tema", " A1 ")[0]["id"], "ISO-02")
        for text in ("Exploded view of a shoe", "Exploded view of a coffee grinder",
                     "Exploded view of a water bottle", "Exploded view of an air fryer"):
            with self.subTest(text=text):
                _, unsupported = resolve_style(text)
                self.assertTrue(unsupported["fallback"])
                self.assertIn("GLB", " ".join(unsupported["unmetPrerequisites"]))

    def test_talking_head_build_keeps_route_metadata(self):
        from production_pipeline import produce_project

        from media_tools import run_media

        with tempfile.TemporaryDirectory() as folder:
            footage = Path(folder) / "source.mp4"
            run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                       "color=c=blue:s=320x180:r=30:d=1.2", "-f", "lavfi", "-i",
                       "sine=frequency=440:duration=1.2", "-c:v", "libx264", "-threads", "2",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", str(footage)])
            out = Path(folder) / "speaker"
            result = produce_project("Hal yang paling mahal kalau buat kontennya itu ngeditnya.", out,
                                     input_video=footage, style=" AUTO ", tracking="none", offline=True)
            decision = result["styleDecision"]
            self.assertEqual((decision["mode"], decision["selectedStyle"]), ("auto", "TH-05"))
            for name in ("timeline.json", "visual_blueprint.json"):
                report = json.loads((out / "src" / name).read_text("utf-8"))
                self.assertEqual(report["styleDecision"], decision)

    def test_cli_and_mcp_share_omitted_auto_and_explicit_decisions(self):
        from semantic_visual_architect import resolve_style

        def build(prompt, *_args, **options):
            return {"styleDecision": resolve_style(prompt, options.get("style"))[1]}

        for style in (None, " AUTO ", "A1"):
            argv = ["fast_produce.py", "--prompt", "Animasi stickman.", "--out-dir", "unused"]
            params = {"prompt_or_script": "Animasi stickman.", "out_dir": "unused"}
            if style is not None:
                argv.extend(["--style", style])
                params["style_preset"] = style
            with patch("production_pipeline.produce_project", side_effect=build), patch.object(sys, "argv", argv):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    fast_produce.main()
                expected = json.loads(output.getvalue())["styleDecision"]
                for tool in ("step0_interactive_wizard_or_direct_route", "step1_fast_produce_scene"):
                    self.assertEqual(mcp_server.handle_call_tool(tool, params)["styleDecision"], expected)


if __name__ == "__main__":
    unittest.main()

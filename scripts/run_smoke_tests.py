#!/usr/bin/env python3
"""Compatibility smoke checks for builds, style registration, media editing, and MCP.

Visual composition, all narration clips, caption boundaries, and complete MP4
exports are covered by the regression tests in tests/. Registered style IDs do
not by themselves prove every visual feature described in references/.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
PY = sys.executable


def run_cmd(cmd, expect_fail=False, input_text=None):
    proc = subprocess.run(cmd, input=input_text, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if expect_fail:
        if proc.returncode == 0:
            raise AssertionError(f"Expected command to fail, but succeeded: {cmd}")
        return proc
    if proc.returncode != 0:
        raise AssertionError(f"Command failed ({proc.returncode}): {cmd}\nSTDERR: {proc.stderr}\nSTDOUT: {proc.stdout}")
    if any(str(part).endswith("fast_produce.py") for part in cmd):
        assert json.loads(proc.stdout)["auditStatus"] == "PASSED"
    return proc


def main():
    results = []
    with tempfile.TemporaryDirectory(prefix="amv_smoke_") as tmp:
        tmp_dir = Path(tmp)

        # Test 1: 9:16 basic (2400 frames, 1080x1920, audio present)
        d916 = tmp_dir / "t1_916"
        run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", "Perbandingan efisiensi pemanas air", "--style", "VS-01", "--ratio", "9:16", "--out-dir", str(d916)])
        tl_916 = json.loads((d916 / "src" / "timeline.json").read_text(encoding="utf-8"))
        assert tl_916["totalFrames"] == 2400 and tl_916["safeZones"]["width"] == 1080 and tl_916["safeZones"]["height"] == 1920
        assert (d916 / "assets" / "audio" / "master_mix.wav").stat().st_size > 10000
        results.append({"test": "1_9x16_basic", "passed": True, "resolution": "1080x1920", "frames": 2400})

        # Test 2: 16:9 basic (1920x1080 stage & CSS)
        d169 = tmp_dir / "t2_169"
        run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", "Arsitektur jaringan satelit", "--style", "RAD-03", "--ratio", "16:9", "--out-dir", str(d169)])
        tl_169 = json.loads((d169 / "src" / "timeline.json").read_text(encoding="utf-8"))
        html_169 = (d169 / "index.html").read_text(encoding="utf-8")
        assert tl_169["safeZones"]["width"] == 1920 and tl_169["safeZones"]["height"] == 1080
        assert "width: 1920px;" in html_169 and "height: 1080px;" in html_169
        results.append({"test": "2_16x9_basic", "passed": True, "resolution": "1920x1080"})

        # Test 3: 6 ronde -> 3600 frames
        d6r = tmp_dir / "t3_6rounds"
        script_6r = "\n".join(f"RONDE {i}: Penjelasan tahap ke-{i} secara lengkap." for i in range(1, 7))
        run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", script_6r, "--style", "DOC-06", "--out-dir", str(d6r)])
        tl_6r = json.loads((d6r / "src" / "timeline.json").read_text(encoding="utf-8"))
        assert tl_6r["totalFrames"] == 3600 and len(tl_6r["scenes"]) == 6
        results.append({"test": "3_6_rounds_3600_frames", "passed": True, "frames": tl_6r["totalFrames"]})

        # Test 4: 1 ronde -> 600 frames
        d1r = tmp_dir / "t4_1round"
        run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", "RONDE 1: Satu fakta singkat padat.", "--style", "ISO-02", "--out-dir", str(d1r)])
        tl_1r = json.loads((d1r / "src" / "timeline.json").read_text(encoding="utf-8"))
        assert tl_1r["totalFrames"] == 600 and len(tl_1r["scenes"]) == 1
        results.append({"test": "4_1_round_600_frames", "passed": True, "frames": tl_1r["totalFrames"]})

        # Test 5: Brand leak check ("cara membuat kopi") -> No unrelated social handle or fabricated "45%"
        dkopi = tmp_dir / "t5_kopi"
        run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", "cara membuat kopi", "--style", "VS-01", "--out-dir", str(dkopi)])
        kopi_tl_txt = (dkopi / "src" / "timeline.json").read_text(encoding="utf-8")
        kopi_html_txt = (dkopi / "index.html").read_text(encoding="utf-8")
        assert not re.search(r"(?<![\w])@[a-z0-9_]+\.[a-z]{2,}", kopi_tl_txt, re.I) and "45%" not in kopi_tl_txt
        assert not re.search(r"(?<![\w])@[a-z0-9_]+\.[a-z]{2,}", kopi_html_txt, re.I)
        results.append({"test": "5_zero_brand_or_stat_leak", "passed": True})

        # Test 6: All 10 style IDs registered + invalid style rejected
        all_styles = ["VS-01", "ISO-02", "RAD-03", "PAN-04", "TH-05", "DOC-06", "BENTO-07", "NODE-08", "SIM-09", "SHADER-10"]
        layouts_seen = set()
        for st in all_styles:
            dst = tmp_dir / f"style_{st}"
            run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", f"Uji gaya {st}", "--style", st, "--rounds", "1", "--out-dir", str(dst)])
            bp = json.loads((dst / "src" / "visual_blueprint.json").read_text(encoding="utf-8"))
            layouts_seen.add(bp["archetype"]["layoutMode"])
        assert len(layouts_seen) == 10
        run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", "Uji gagal", "--style", "INVALID-STYLE-99", "--out-dir", str(tmp_dir / "bad")], expect_fail=True)
        results.append({"test": "6_registered_style_ids_and_invalid_rejected", "passed": True, "uniqueLayoutModes": len(layouts_seen)})

        # Test 7: Offline mode (--offline)
        doff = tmp_dir / "t7_offline"
        run_cmd([PY, str(SCRIPT_DIR / "fast_produce.py"), "--prompt", "Mode tanpa internet", "--style", "BENTO-07", "--offline", "--out-dir", str(doff)])
        html_off = (doff / "index.html").read_text(encoding="utf-8")
        assert "fonts.googleapis.com" not in html_off and "cdnjs.cloudflare.com" not in html_off
        results.append({"test": "7_offline_self_contained", "passed": True})

        # Test 8 & 11: Real FFmpeg video + audio muxing + OpenCV talking-head editing + ffprobe check
        if shutil.which("ffmpeg") and shutil.which("ffprobe"):
            sample_mp4 = tmp_dir / "sample_input.mp4"
            # Generate a continuous 2-second tone/video; multi-cut silence editing is tested in tests/test_priority_one.py.
            run_cmd([
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", "testsrc=duration=2:size=1920x1080:rate=30",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
                "-c:a", "aac", "-b:a", "128k",
                str(sample_mp4)
            ])
            d_vid = tmp_dir / "t8_vid_edit"
            run_cmd([
                PY, str(SCRIPT_DIR / "fast_produce.py"),
                "--input-video", str(sample_mp4),
                "--prompt", "Analisis video input nyata dengan OpenCV dan FFmpeg.",
                "--style", "TH-05",
                "--ratio", "16:9",
                "--out-dir", str(d_vid)
            ])
            edited_out = d_vid / "out" / "talking_head_edited.mp4"
            assert edited_out.exists() and edited_out.stat().st_size > 1000
            probe_res = run_cmd([
                "ffprobe", "-v", "error",
                "-show_entries", "stream=codec_type,width,height",
                "-of", "json", str(edited_out)
            ])
            probe_json = json.loads(probe_res.stdout)
            codec_types = {s.get("codec_type") for s in probe_json.get("streams", [])}
            assert "video" in codec_types and "audio" in codec_types
            results.append({"test": "8_talking_head_edit_video_and_audio_streams", "passed": True, "streams": sorted(codec_types)})

        # Test 9: MCP Server initialize + tools/list
        mcp_input = (
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n"
        )
        mcp_proc = run_cmd([PY, str(SCRIPT_DIR / "mcp_server.py")], input_text=mcp_input)
        lines = [json.loads(line) for line in mcp_proc.stdout.strip().splitlines() if line.strip()]
        assert lines[0]["result"]["serverInfo"]["version"] == "5.1.0"
        tool_names = [t["name"] for t in lines[1]["result"]["tools"]]
        assert set(tool_names) == {
            "step0_interactive_wizard_or_direct_route", "step1_fast_produce_scene", "render_brand_motion",
            "step3_get_visual_factory_blueprint", "step4_validate_and_autocorrect_scene",
        }
        results.append({"test": "10_mcp_server_protocol", "passed": True, "tools": tool_names})

    print(json.dumps({"version": "5.1.0", "status": "ALL_SMOKE_TESTS_PASSED", "results": results}, indent=2))


if __name__ == "__main__":
    main()

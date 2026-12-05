# MCP lokal

Server `scripts/mcp_server.py` menerima JSON-RPC melalui stdin dan menulis
respons ke stdout. Jalankan [instalasi](../docs/INSTALLATION.md) sebelum
memakai tool build. Pilih executable Python dan path absolut server agar
konfigurasi berfungsi dari direktori kerja lain.

```text
python scripts/init_studio_project.py --dir auto-motion-workspace
```

Workspace baru mendapat `.mcp.json` dan `opencode.json` dengan interpreter
aktif. Gunakan struktur konfigurasi yang didukung oleh klien. Kirim path
sumber dan tujuan absolut jika direktori kerja klien tidak ditetapkan.

| Tool | Pemakaian |
| --- | --- |
| `step0_interactive_wizard_or_direct_route` | Tanpa naskah, footage, atau model, mengembalikan menu. Untuk build, kirim opsi yang sama dengan step1, termasuk `out_dir`. |
| `step1_fast_produce_scene` | Build ke `out_dir` baru atau kosong. Untuk video, kirim `input_video`. Opsi tambahan mencakup `captions` atau `transcribe: "auto"` dengan backend lokal yang tersedia. |
| `render_brand_motion` | Render brief dengan `brief` dan `out`. Untuk brief dengan tanda yang dilindungi, kirim path SVG lokal lewat `logo`. Opsi `frame` mengekspor PNG pada fps yang dipilih. [Koreografi, preview dan master](professional-brand-motion.md) |
| `step3_get_visual_factory_blueprint` | Membaca referensi yang tersedia melalui `blueprint_name`. |
| `step4_validate_and_autocorrect_scene` | Audit dan koreksi HTML yang ditunjuk oleh `html_path` dan `timeline_path`. |

Untuk build footage dengan score referensi, sertakan `reference_match` dan `shot_plan` versi 2 pada step1. Hasil menyertakan `referenceReportPath` dan `referencePairsPath` untuk review privat. [Format score dan perbandingan](talking-head-reference-matching.md)

Biarkan `style_preset` kosong untuk routing otomatis atau pilih kode preset.
Build preset dan footage mengembalikan `styleDecision`. Jika pemisah angka ambigu,
kirim `number_locale` dengan nilai `id` atau `en`. Opsi `scene_plan`, `sound_plan`, `shot_plan`, `tracking_python`,
dan `rotoscope` mengikuti CLI. `matte_window: [START, END]` memakai detik edit. `director_draft`, `caption_reveal`, `asr_backend` dan kontrol grading juga mengikuti CLI. Kontrol `caption_design` serta `subject_exit_ms` dibaca dari JSON `shot_plan` versi 2. Visual QA dan render dijalankan melalui
`verify_and_render.js`. [Alur edit](talking-head-edits.md) · [CLI](cli-scripts-and-mcp-bundle.md)

Untuk build authored lewat step0 atau step1, kirim `artwork` (direktori lokal), `prompt_or_script` dengan `RONDE` eksplisit, dan `out_dir`. Opsi authored mencakup `aspect_ratio`, `round_seconds`, `audio_manifest`, `font_profile`, `audio_profile`, `sound_plan`, `strict_native` dan `three`. Builder memakai direktori, timeline, dan audio yang sama dengan `author_motion.py`. Hasil memberi status `AUTHORED_BUILD_COMPLETE` dan path `html` untuk QA serta ekspor. [Keyframe dan SFX berbasis aksi](authored-motion-and-action-sound.md)

Simpan `design` pada berkas `scene_plan` untuk preset atau footage, `motion-plan.json` di direktori `artwork` untuk authored, dan berkas `brief` untuk brand. Jalankan UNSLOP pada interval render aktual. Baca `designQuality` dari JSON render atau `render_brand_motion` dan tindak lanjuti peringatan yang relevan. Review visual dan audio dicatat tersendiri. [Creative Design Constitution](creative-design-constitution.md)

## Konfigurasi repo existing


> **Windows vs Linux/macOS Note**: On Windows PowerShell, use `"python"` as the command. On Linux/macOS, use `"python3"` (or let `python scripts/init_studio_project.py --dir ./my-studio` auto-detect your current Python interpreter).

### A. OpenCode (`opencode.json` in project root — Windows)
```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "auto-motion-video-editor": {
      "type": "local",
      "command": ["python", "scripts/mcp_server.py"],
      "enabled": true
    }
  }
}
```

### B. Claude Code (`.mcp.json` in project root or via PowerShell)
```json
{
  "mcpServers": {
    "auto-motion-video-editor": {
      "command": "python",
      "args": ["scripts/mcp_server.py"]
    }
  }
}
```
PowerShell registration command:
```powershell
claude mcp add auto-motion-video-editor -- python scripts/mcp_server.py
```

---

For an adaptive talking-head edit send `input_video` and `talking_head_style` (`TH-03` for a clean composition, `TH-05` for a high-energy explainer). Supply `tracking_python` with `tracking: "mediapipe"` for measured gesture and torso composition. Optional `caption_alignment: "consensus"` needs two checksum-verified local whisper.cpp models. Add `talking_head_cues` for individual overrides or `shot_plan` for complete authored timing. Cue times use the edited clock. [Shot plan and preview workflow](talking-head-edits.md)

For an explicitly requested matte comparison pass `rotoscope: true` and `matte_profile: pose-consensus` to step1_fast_produce_scene. The matching CLI options are `--rotoscope --matte-profile pose-consensus`. Both accept v2 caption motion and measured gesture actions through shot_plan.

For talking-head plans, `step1_fast_produce_scene` accepts the same `shot_plan` and `matte_profile: "pose-flow"` with `rotoscope: true` as the CLI. Set `transcribe: "auto"` with `asr_backend: "whisper.cpp"` to use a locally configured CPU executable and multilingual GGML model. It shares the same caption and cut pipeline as the default `faster-whisper` backend. For a supplied official small snapshot, set `AMV_ASR_MODEL` and `AMV_ASR_MANIFEST` in the worker environment. The latter names a trusted local copy of the official pinned Hub model metadata with file sizes and blob/LFS digests. An integrity failure stops the build. [Production contract](talking-head-edits.md)


Untuk R4, gunakan `asr_profile: "high-pass"` atau `"speech-band"` atau `asr_window: [start, end]` dengan backend whisper.cpp dan `transcribe: "auto"`. Gunakan `matte_profile: "modnet"` dan `rotoscope: true` untuk memakai model ONNX lokal yang sudah diverifikasi. Environment worker dan opsi shot plan sama dengan CLI. [Konfigurasi R4](talking-head-edits.md)

An authored `step1_fast_produce_scene` build stages the same `StudioMotionGraphics` helpers as `author_motion.py`. Use `three: true` when artwork maps the same carrier into the local Three.js scene. [Typography and matching frames](authored-motion-graphics.md)

Author material scenes with `three: true` and use `stage.useStudioEnvironment()` in the staged artwork module. Motion-plan `events` appear in the build's `src/timeline.json` for frame-based cue sheets. An explicit silent `sound_plan` keeps the mix silent while preserving cues. [Studio rendering](authored-three-production.md#pencahayaan-studio-dan-refraksi) · [Cue contract](authored-motion-and-action-sound.md#motion-events-untuk-cue-sheet)

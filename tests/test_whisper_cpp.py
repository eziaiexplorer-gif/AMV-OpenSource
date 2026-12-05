import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from media_tools import run_media
from mcp_server import handle_call_tool
from speech_transcription import transcribe_source, TranscriptionUnavailable


class WhisperCppIntake(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.mp4"
        run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=160x96:r=30:d=4",
                   "-f", "lavfi", "-i", "aevalsrc=0.15*sin(440*2*PI*t)*(lt(t\\,0.85)+gte(t\\,2.8)):d=4",
                   "-c:v", "libx264", "-threads", "1", "-c:a", "aac", str(self.source)])
        self.model = self.root / "ggml-base-q5_1.bin"
        self.model.write_bytes(b"ASR model identity fixture")
        self.cli = self.root / "whisper-cli"
        # Executable contract fixture. FFmpeg ingest and production remap run for real.
        self.cli.write_text(f"#!{sys.executable}\n" + """
import json
from pathlib import Path
import sys
import wave
args = sys.argv[1:]
def arg(k): return args[args.index(k)+1]
assert arg("--language") == "id"
assert arg("--max-len") == "1" and "--split-on-word" in args and "--no-gpu" in args
with wave.open(arg("--file")) as audio:
    assert (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) == (16000, 1, 2)
    duration = audio.getnframes() / audio.getframerate()
segments = [
    {"text":" Mulai", "offsets":{"from":200, "to":700}},
    {"text":" sekarang.", "offsets":{"from":3100, "to":3500}},
]
if duration < 2:
    segments = segments[:1]
Path(arg("--output-file") + ".json").write_text(json.dumps(
    {"result": {"language": "id"}, "transcription": segments}))
""")
        self.cli.chmod(0o700)
        self.env = {
            "AMV_WHISPER_CPP_CLI": str(self.cli),
            "AMV_WHISPER_CPP_MODEL": str(self.model),
            "AMV_WHISPER_CPP_SHA256": hashlib.sha256(self.model.read_bytes()).hexdigest(),
            "AMV_ASR_CACHE": str(self.root / "asr-cache"),
        }

    def test_mcp_preserves_whisper_words_and_remaps_after_cut(self):
        out = self.root / "project"
        with patch.dict("os.environ", self.env):
            handle_call_tool("step1_fast_produce_scene", {
                "out_dir": str(out), "input_video": str(self.source), "transcribe": "auto",
                "asr_backend": "whisper.cpp", "cut_style": "natural", "tracking": "none", "offline": True})
        draft = json.loads((out / "src/asr.json").read_text())
        self.assertEqual(draft["backend"], "whisper.cpp")
        self.assertEqual(draft["review_status"], "unreviewed")
        self.assertEqual(draft["words"][1], {"word": "sekarang.", "start": 3.1, "end": 3.5})
        timeline = json.loads((out / "src/timeline.json").read_text())
        decision = timeline["talkingHead"]
        self.assertEqual(decision["captionReview"]["backend"], "whisper.cpp")
        self.assertEqual(len(decision["ffmpegProcessing"]["timeMap"]), 2)
        words = [w for scene in timeline["scenes"] for w in scene["wordTokens"]]
        self.assertEqual(words[1]["word"], "sekarang.")
        self.assertLess(words[1]["startFrame"], 3.1 * timeline["fps"])
        self.assertEqual(words[1]["timestampOrigin"], "asr")

    def test_checksum_is_enforced_even_when_cache_exists(self):
        with patch.dict("os.environ", self.env):
            one = transcribe_source(self.source, self.root / "one", backend="whisper.cpp")
            two = transcribe_source(self.source, self.root / "two", backend="whisper.cpp")
            self.assertEqual(one["cache_key"], two["cache_key"])
            self.model.write_bytes(b"changed model")
            with self.assertRaisesRegex(ValueError, "checksum"):
                transcribe_source(self.source, self.root / "three", backend="whisper.cpp")

    def test_profile_and_window_change_cache_and_keep_source_clock(self):
        with patch.dict("os.environ", self.env):
            baseline = transcribe_source(self.source, self.root / "initial", backend="whisper.cpp")
            revised = transcribe_source(self.source, self.root / "window", backend="whisper.cpp",
                                        asr_profile="high-pass", asr_window=[.25, 4])
        self.assertAlmostEqual(revised["words"][1]["start"], 3.35)
        self.assertNotEqual(revised["cache_key"], baseline["cache_key"])
        self.assertEqual(revised["parameters"]["asr_profile"], "high-pass")

    def test_pause_segmented_decodes_each_bounded_span_on_the_source_clock(self):
        with patch.dict("os.environ", self.env):
            result = transcribe_source(self.source, self.root / "segmented", backend="whisper.cpp",
                                       asr_profile="pause-segmented", asr_window=[.25, 4])
        self.assertEqual([word["word"] for word in result["words"]], ["Mulai", "Mulai"])
        self.assertAlmostEqual(result["words"][0]["start"], .45)
        # The second chunk retains its own start, the input window offset and breath pad.
        self.assertAlmostEqual(result["words"][1]["start"], 2.84, delta=.04)

    def test_missing_local_binary_reports_unavailable(self):
        with patch.dict("os.environ", dict(self.env, AMV_WHISPER_CPP_CLI=str(self.root / "absent"))):
            with self.assertRaises(TranscriptionUnavailable):
                transcribe_source(self.source, self.root / "out", backend="whisper.cpp")


class WordOffsets(unittest.TestCase):
    def test_bounded_decode_marks_decoder_overhang_and_rejects_larger_offsets(self):
        from whisper_cpp_asr import read_words
        draft = {"transcription": [
            {"text": " sih?", "offsets": {"from": 3730, "to": 4020}},
        ]}
        self.assertEqual(read_words(draft, 3.9, end_padding=.24),
                         [{"word": "sih?", "start": 3.73, "end": 3.9, "timestampOrigin": "estimated"}])
        draft["transcription"][0]["offsets"]["to"] = 4500
        with self.assertRaisesRegex(ValueError, "timestamp"):
            read_words(draft, 3.9, end_padding=.24)

    def test_wrapped_segment_ends_at_last_lexical_token_and_keeps_punctuation(self):
        from whisper_cpp_asr import read_words

        segments = [
            {"text": "“", "offsets": {"from": 70, "to": 90}},
            {"text": " Mulai", "offsets": {"from": 100, "to": 2800}, "tokens": [
                {"text": " Mul", "offsets": {"from": 100, "to": 250}},
                {"text": "ai", "offsets": {"from": 250, "to": 500}},
                {"text": "[_TT_200]", "offsets": {"from": 500, "to": 2800}},
            ]},
            {"text": "!”", "offsets": {"from": 500, "to": 500}},
            {"text": " Sekarang.", "offsets": {"from": 2800, "to": 3200}},
        ]
        self.assertEqual(read_words({"transcription": segments}, 3.2), [
            {"word": "“Mulai!”", "start": .10, "end": .5},
            {"word": "Sekarang.", "start": 2.8, "end": 3.2},
        ])

    def test_lexical_token_can_end_before_whisper_padding(self):
        from whisper_cpp_asr import read_words

        segments = [{"text": " Selesai.", "offsets": {"from": 12100, "to": 12500}, "tokens": [
            {"text": " Selesai", "offsets": {"from": 12100, "to": 12270}},
            {"text": ".", "offsets": {"from": 12390, "to": 12390}},
            {"text": "[_TT_1250]", "offsets": {"from": 12500, "to": 12500}},
        ]}]
        self.assertEqual(read_words({"transcription": segments}, 12.4),
                         [{"word": "Selesai.", "start": 12.10, "end": 12.27}])

    def test_zero_length_word_preserves_text_without_fake_word_highlight(self):
        from speech_transcription import align_owner_words
        from whisper_cpp_asr import read_words

        transcript = [
            {"text": " Ini", "offsets": {"from": 100, "to": 100}},
            {"text": " cadangan", "offsets": {"from": 100, "to": 400}},
            {"text": " saja.", "offsets": {"from": 400, "to": 400}},
            {"text": " Lanjut.", "offsets": {"from": 600, "to": 900}},
        ]
        words, _ = align_owner_words("", read_words({"transcription": transcript}, 2.0))
        self.assertEqual(words, [
            {"word": "Ini cadangan saja.", "start": .1, "end": .4, "timestampOrigin": "estimated"},
            {"word": "Lanjut.", "start": .6, "end": .9, "timestampOrigin": "asr"},
        ])

    def test_segment_timing_does_not_pass_as_word_timing(self):
        from whisper_cpp_asr import read_words

        for text, to in (("Mulai sekarang", 500), ("Sekarang", 9000), ("Sekarang", 90)):
            with self.subTest(text=text, to=to), self.assertRaisesRegex(ValueError, "timestamp"):
                read_words({"transcription": [{"text": text, "offsets": {"from": 100, "to": to}}]}, 3.2)

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from media_tools import run_media
from mcp_server import handle_call_tool
from production_pipeline import produce_project
from timeline_tools import remap_caption_words


class CaptionIntakeTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.video = self.root / "source.mp4"
        run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=160x90:d=1",
                   "-f", "lavfi", "-i", "sine=d=1", "-c:v", "libx264", "-threads", "1", "-c:a",
                   "aac", str(self.video)])
        self.draft = {"text": "Pakai Python sekarang.", "words": [
            {"word": "Pakai", "start": .10, "end": .21},
            {"word": "Python", "start": .23, "end": .48},
            {"word": "sekarang.", "start": .51, "end": .79},
        ], "timestamp_origin": "asr", "review_status": "unreviewed"}

    def timeline(self):
        return json.loads((self.root / "project/src/timeline.json").read_text())

    def test_imported_estimated_word_keeps_provenance_through_edit(self):
        words = [dict(self.draft["words"][0], timestampOrigin="estimated", timingEvidence="asr-estimate")]
        path = self.root / "captions.json"
        path.write_text(json.dumps(words))
        produce_project("", self.root / "project", input_video=self.video, captions=path,
                        tracking="none", offline=True)
        token = self.timeline()["scenes"][0]["wordTokens"][0]
        self.assertEqual((token["timestampOrigin"], token["timingEvidence"]), ("estimated", "asr-estimate"))

    def test_video_only_intake_and_asr_origin(self):
        with patch("speech_transcription.transcribe_source", return_value=self.draft):
            produce_project("", self.root / "project", input_video=self.video, offline=True,
                            tracking="none", transcribe="auto")
        self.assertEqual(self.timeline()["scenes"][0]["captionTiming"], "asr")
        self.assertEqual(self.timeline()["scenes"][0]["wordTokens"][1]["timestampOrigin"], "asr")

    def test_kinetic_caption_mode_marks_asr_timing_as_estimated(self):
        with patch("speech_transcription.transcribe_source", return_value=self.draft):
            handle_call_tool("step1_fast_produce_scene", {
                "out_dir": str(self.root / "project"), "input_video": str(self.video),
                "transcribe": "auto", "offline": True, "tracking": "none", "caption_reveal": "word",
            })
        scene = self.timeline()["scenes"][0]
        self.assertEqual(scene["captionReveal"], "word")
        self.assertTrue(all(token["timestampOrigin"] == "estimated" for token in scene["wordTokens"]))
        self.assertEqual(scene["wordTokens"][1]["timingEvidence"], "asr-estimate")

    def test_director_draft_from_asr_through_mcp(self):
        with patch("speech_transcription.transcribe_source", return_value=self.draft) as local_asr:
            result = handle_call_tool("step1_fast_produce_scene", {
                "out_dir": str(self.root / "project"), "input_video": str(self.video),
                "transcribe": "auto", "offline": True, "tracking": "none", "director_draft": True,
            })
        self.assertEqual(local_asr.call_count, 1)
        timeline = self.timeline()
        self.assertEqual(timeline["audioMode"], "original")
        self.assertFalse(timeline["scenes"][0]["captionHighlight"])
        self.assertEqual(timeline["talkingHead"]["shotPlan"]["treatments"][0]["captionDesign"], "editorial")
        self.assertEqual(timeline["talkingHead"]["shotPlan"]["treatments"][0]["captionBand"], "tracked")
        self.assertEqual(timeline["talkingHead"]["shotPlan"]["camera"][0]["keyframes"][0]["openness"], 1)
        report = json.loads(Path(result["directorReportPath"]).read_text())
        self.assertEqual(report["clock"]["timeMapDigest"], timeline["tracking"]["timeMapDigest"])
        self.assertEqual(report["captionStatus"], "unreviewed")
        self.assertEqual(report["beats"][0]["automaticTreatment"], "speaker")
        self.assertEqual(report["beats"][0]["gestureCandidates"], [])

    def test_owner_text_survives_asr_substitution_through_mcp(self):
        with patch("speech_transcription.transcribe_source", return_value=self.draft):
            handle_call_tool("step1_fast_produce_scene", {"prompt_or_script": "Pakai React sekarang.",
                "out_dir": str(self.root / "project"), "input_video": str(self.video), "transcribe": "auto",
                "tracking": "none", "offline": True})
        tokens = self.timeline()["scenes"][0]["wordTokens"]
        self.assertEqual([w["word"] for w in tokens], ["Pakai", "React", "sekarang."])
        self.assertEqual([w["timestampOrigin"] for w in tokens], ["asr", "estimated", "asr"])
        self.assertEqual(self.timeline()["talkingHead"]["captionReview"]["reviewStatus"], "mismatch")

    def test_supplied_words_never_start_asr_even_if_owner_text_differs(self):
        words = self.root / "words.json"
        words.write_text(json.dumps([{"word": "Supplied", "start": .1, "end": .5}]))
        with patch("speech_transcription.transcribe_source", side_effect=AssertionError("ASR must not run")):
            produce_project("Other text", self.root / "project", input_video=self.video, offline=True,
                            tracking="none", transcribe="auto", captions=words)
        self.assertEqual(self.timeline()["scenes"][0]["wordTokens"][0]["word"], "Supplied")
        self.assertEqual(self.timeline()["scenes"][0]["captionTiming"], "supplied")

    def test_phrase_policy_uses_reviewed_text_without_promoting_estimated_timing(self):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps({"version": 2, "title": "Editorial",
            "caption_phrases": [{"start": .1, "end": .8, "text": "Pakai React sekarang."}],
            "treatments": [{"id": "editorial", "mode": "speaker", "start": 0, "end": .9,
                            "caption_design": "editorial", "sourceQuote": "Pakai React",
                            "reason": "Editorial text carries the statement."}]}))
        with patch("speech_transcription.transcribe_source", return_value=self.draft):
            result = handle_call_tool("step1_fast_produce_scene", {"prompt_or_script": "Pakai React sekarang.",
                "out_dir": str(self.root / "project"), "input_video": str(self.video), "transcribe": "auto",
                "tracking": "none", "offline": True, "shot_plan": str(plan), "caption_highlight": "phrase",
                "director_draft": True})
        timeline = self.timeline()
        self.assertFalse(timeline["scenes"][0]["captionHighlight"])
        shot = timeline["talkingHead"]["shotPlan"]
        self.assertEqual(shot["treatments"][0]["id"], "editorial")
        self.assertEqual(shot["treatments"][0]["captionDesign"], "editorial")
        self.assertEqual(shot["captionPhrases"][0]["words"][1]["word"], "React")
        self.assertTrue(all(w["timestampOrigin"] == "estimated" for w in shot["captionPhrases"][0]["words"]))
        self.assertEqual(json.loads(Path(result["directorReportPath"]).read_text())["treatmentOrigin"],
                         "supplied-shot-plan")

    def test_asr_empty_and_invalid_timing_rejected_and_valid_origin_survives_cut(self):
        from speech_transcription import validated_result
        for words in ([], [{"word": "edit", "start": .5, "end": .1}]):
            with self.assertRaisesRegex(ValueError, "Captions|Caption timestamps"):
                validated_result(dict(self.draft, words=words))
        mapped = remap_caption_words([{"word": "edit", "start": 3.2, "end": 3.6, "timestampOrigin": "asr"}],
            [{"sourceStart": 3, "sourceEnd": 4, "outputStart": 1, "outputEnd": 2}])
        self.assertAlmostEqual(mapped[0]["start"], 1.2)
        self.assertEqual(mapped[0]["timestampOrigin"], "asr")

class AlignmentBoundaryTests(unittest.TestCase):
    def test_missing_inserted_repeated_and_cut_words_keep_owner_order(self):
        from speech_transcription import align_owner_words
        asr = [dict(word=w, start=i*.25, end=(i+1)*.25)
               for i, w in enumerate("Pakai Python sekarang.".split())]
        segments = [dict(sourceStart=0, sourceEnd=.19, outputStart=0),
                    dict(sourceStart=.22, sourceEnd=.75, outputStart=.19)]
        for text in ("Halo Pakai Python sekarang.", "Pakai lagi Python sekarang.",
                     "Pakai Python sekarang. Ya", "Pakai Python Python sekarang.", "Pakai sekarang."):
            with self.subTest(text=text):
                aligned, changes = align_owner_words(text, asr)
                self.assertTrue(changes)
                words = remap_caption_words(aligned, segments)
                self.assertEqual(" ".join(w["word"] for w in words), text)
                previous = 0
                for w in aligned:
                    self.assertLessEqual(previous, w["start"])
                    self.assertLess(w["start"], w["end"])
                    self.assertLessEqual(w["end"], .75)
                    previous = w["end"]

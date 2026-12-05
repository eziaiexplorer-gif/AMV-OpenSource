import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from caption_alignment import caption_pages, compare_heldout_attention, consensus_page


class HeldoutAttentionTests(unittest.TestCase):
    def setUp(self):
        self.timeline = {
            "fps": 10, "totalFrames": 12,
            "talkingHead": {"ffmpegProcessing": {"timeMap": [{"outputStart": 0, "outputEnd": 1.2}]}},
            "scenes": [{"wordTokens": [
                {"id": "a", "word": "Malam,", "startFrame": 1, "endFrame": 3},
                {"id": "b", "word": "di sana", "startFrame": 2, "endFrame": 6},
                {"id": "c", "word": "senyap.", "startFrame": 7, "endFrame": 11}]}]}
        self.whisper = {"transcription": [{"tokens": [
            {"text": "[_BEG_]", "t_dtw": -1}, {"text": " Mal", "t_dtw": 15},
            {"text": "am", "t_dtw": 20}, {"text": ",", "t_dtw": 23},
            {"text": " di", "t_dtw": 60}, {"text": " sana", "t_dtw": 70},
            {"text": " berbeda", "t_dtw": 89}]}]}

    def test_word_starts_from_first_subtoken_and_exclusive_end(self):
        candidate = copy.deepcopy(self.timeline)
        candidate["scenes"][0]["wordTokens"][1].update(startFrame=3, endFrame=7)
        result = compare_heldout_attention(self.timeline, candidate, self.whisper)
        self.assertEqual(result["comparableSlots"], 2)
        self.assertEqual(result["baseline"]["attentionWithinSlot"], 1)
        self.assertEqual(result["candidate"]["attentionWithinSlot"], 2)
        self.assertEqual(result["baseline"]["overlapFrames"], 1)
        self.assertEqual(result["candidate"]["overlapFrames"], 0)

    def test_rejects_disabled_attention_and_different_edits(self):
        with self.assertRaisesRegex(ValueError, "attention"):
            compare_heldout_attention(self.timeline, self.timeline,
                                      {"transcription": [{"tokens": [{"text": " a", "t_dtw": -1}]}]})
        other = copy.deepcopy(self.timeline)
        other["talkingHead"]["ffmpegProcessing"]["timeMap"][0]["outputEnd"] = 1
        with self.assertRaisesRegex(ValueError, "same edit"):
            compare_heldout_attention(self.timeline, other, self.whisper)


class CaptionConsensusTests(unittest.TestCase):
    def test_paired_attention_preserves_editor_spelling_and_estimated_provenance(self):
        page = [dict(word="Pakai ChatGPT, nggak?", start=.25, end=1.52)]
        def decoder(words):
            return {"transcription": [{"tokens": [dict(text=" "+word,t_dtw=frame) for word,frame in words]}]}
        base = decoder([("pakai",33),("chat",69),("GPT",78),("gak",115)])
        small = decoder([("pakai",37),("chatgpt",75),("nggak",126)])
        improved, status = consensus_page(page,[base,small],0,[.32,.70,1.18])
        self.assertEqual(status,"word-estimate")
        self.assertEqual([w["word"] for w in improved],["Pakai","ChatGPT,","nggak?"])
        self.assertEqual([w["start"] for w in improved],[.32,.70,1.18])
        self.assertEqual({w["timestampOrigin"] for w in improved},{"estimated"})
        wrong = decoder([("pakai",37),("claude",75),("nggak",126)])
        self.assertEqual(consensus_page(page,[base,wrong],0,[.32,.70,1.18]),(None,"lexical-disagreement"))
        self.assertEqual(consensus_page(page,[base,small],0,[]),(None,"insufficient-acoustic-support"))

    def test_explicit_pages_survive_grouping_even_at_punctuation(self):
        words = [dict(word=word,start=i*.25,end=(i+1)*.25,captionPage=page)
                 for i,(word,page) in enumerate([("Satu,",2),("dua",2),("tiga",7)])]
        self.assertEqual([len(page) for page in caption_pages(words)],[2,1])

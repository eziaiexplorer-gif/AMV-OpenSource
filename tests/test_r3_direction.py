import unittest
import test_gesture_motion
from talking_head_shots import gesture_motion
import continuous_tracking


class R3Direction(unittest.TestCase):
    def test_swipe_drives_art_from_directional_distance(self):
        item, cue, timeline = test_gesture_motion.DirectedPerformance().fixture()
        track = timeline["tracking"]
        item.update(phase="onset", drive="travel")
        item["match"].update(type="SWIPE_LEFT", anchor="palm")
        track["gestureEvents"][0].update(type="SWIPE_LEFT", anchor="palm")
        for i, frame in enumerate(track["frames"]):
            frame["hands"][0]["palm"] = [.8 - min(i, 26) / 60, .5]
        result = gesture_motion(item, cue, timeline)
        self.assertEqual(result["travel"][0], 0)
        self.assertEqual(result["travel"][-1], 1)
        self.assertLess(result["apexFrame"], result["releaseFrame"] - 1)
        item["match"]["type"] = track["gestureEvents"][0]["type"] = "SWIPE_RIGHT"
        self.assertFalse(gesture_motion(item, cue, timeline)["enabled"])

    def test_paired_points_require_both_observed_and_end_on_loss(self):
        item, cue, timeline = test_gesture_motion.DirectedPerformance().fixture()
        track = timeline["tracking"]
        item["match"].update(type="PAIRED_POINT", hand="Both")
        item.update(phase="onset", target="follow", hold_ms=0)
        track["gestureEvents"].append(dict(track["gestureEvents"][0], id="b", hands=["Right"], onset=.25))
        track["frames"][23]["hands"].pop()
        result = gesture_motion(item, cue, timeline)
        self.assertEqual(result["onsetFrame"], 15)
        self.assertEqual(result["releaseFrame"], 23)
        self.assertEqual(result["event"]["hands"], ["Left", "Right"])
        self.assertAlmostEqual(result["pinnedAnchor"][0], .525)

    def test_temporal_matte_resets_and_rejects_disocclusion(self):
        import numpy as np
        gray = np.full((64, 96), 100, np.uint8)
        a = np.full(gray.shape, .45, np.float32)
        previous = np.full_like(a, .57)
        self.assertIs(continuous_tracking.stabilize_matte(gray, a, None), a)
        smooth = continuous_tracking.stabilize_matte(gray, a, (gray, previous))
        self.assertGreater(smooth[30, 30], .45)
        background = np.zeros_like(a)
        restored = continuous_tracking.stabilize_matte(gray, background, (gray, previous))
        np.testing.assert_array_equal(restored, background)
        opposite = np.full_like(gray, 255)
        np.testing.assert_allclose(continuous_tracking.stabilize_matte(opposite, a, (gray, previous)), a)

    def test_visual_intent_chooses_authored_example_by_relation_and_subject(self):
        import talking_head_shots as shots
        assets = {"route": {"template":"drawing"}, "section":{"template":"edit-layers"}}
        cue = {"sourceQuote":"Lapisan tanah menahan air", "visual_intent": {
            "relation":"structure", "subject":"Lapisan tanah", "candidates":["route","section"]}}
        self.assertEqual(shots.select_visual(cue, assets, "center"), "section")
        self.assertEqual(shots.select_visual(cue, assets, "insert"), "route")
        cue["visual_intent"]["subject"] = "statistik tren"
        with self.assertRaises(ValueError):
            shots.select_visual(cue, assets, "center")

    def test_offline_weight_verification_checks_lfs_and_git_objects(self):
        import hashlib
        import tempfile
        from pathlib import Path
        import speech_transcription as speech
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            records, digests = [], {}
            for name in ("model.bin", "tokenizer.json", "config.json", "vocabulary.txt"):
                data = name.encode()
                (root/name).write_bytes(data)
                digests[name] = hashlib.sha256(data).hexdigest()
                record = {"rfilename":name, "size":len(data)}
                if name == "model.bin":
                    record["lfs"] = {"sha256":digests[name]}
                else:
                    record["blobId"] = hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
                records.append(record)
            meta = dict(id="Systran/faster-whisper-small", sha="a"*40, siblings=records)
            self.assertEqual(speech.verify_snapshot(root, digests, meta), meta["sha"])
            records[0]["lfs"]["sha256"] = "0"*64
            with self.assertRaises(ValueError):
                speech.verify_snapshot(root, digests, meta)

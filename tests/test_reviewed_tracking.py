from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))


class ReviewedTrackingTests(unittest.TestCase):
    def test_accepts_same_frame_clock_and_refuses_stale_or_partial_tracks(self):
        from continuous_tracking import load_reviewed_tracking

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            video, data = root / 'edited.mp4', root / 'tracking.json'
            video.write_bytes(b'fixture')
            track = dict(version=1, backend='mediapipe', coordinateSystem='normalized-video',
                         timebase='edited', width=1080, height=1920, sourceFps=60, processedFrames=2,
                         frames=[dict(time=0, head=None, hands=[]), dict(time=.016667, head=None, hands=[])],
                         gestureEvents=[], warnings=[], handSupport=True,
                         mediaDigest=hashlib.sha256(b'fixture').hexdigest())
            shape = dict(width=1080, height=1920, fps=60, video={'nb_frames': '2'})
            with patch('media_tools.probe_media', return_value=shape):
                data.write_text(json.dumps(track))
                self.assertEqual(load_reviewed_tracking(data, video, 'auto'), track)
                with self.assertRaisesRegex(ValueError, 'backend'):
                    load_reviewed_tracking(data, video, 'opencv')
                data.write_text(json.dumps({**track, 'frames': track['frames'][:1]}))
                with self.assertRaisesRegex(ValueError, 'coverage'):
                    load_reviewed_tracking(data, video, 'auto')
                data.write_text(json.dumps(track))
                video.write_bytes(b'different edited cut')
                with self.assertRaisesRegex(ValueError, 'digest'):
                    load_reviewed_tracking(data, video, 'auto')

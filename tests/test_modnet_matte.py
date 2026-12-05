import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from modnet_matte import model_size, worker, stabilize_alpha, verify_mask_clock


class ModnetContractTests(unittest.TestCase):
    def test_upstream_resolution_preserves_aspect_at_network_stride(self):
        self.assertEqual(model_size(672, 840), (512, 640))
        self.assertEqual(model_size(840, 672), (640, 512))
        self.assertEqual(model_size(352, 640), (352, 640))
        self.assertEqual(model_size(320, 240), (672, 512))

    def test_clock_tolerates_webm_rounding_but_fails_on_one_missing_or_shifted_frame(self):
        with patch("modnet_matte.presentation_times", side_effect=[[0,.016683,.033367],[0,.017,.033]]):
            verify_mask_clock("plate", "mask", 3)
        for invalid in ([0,.033], [0,.033,.050]):
            with patch("modnet_matte.presentation_times", side_effect=[[0,.016683,.033367],invalid]):
                with self.assertRaisesRegex(RuntimeError, "presentation"):
                    verify_mask_clock("plate", "mask", 3)

    def test_bounded_matte_checks_only_its_rebased_plate_packets(self):
        from modnet_matte import window_frames
        self.assertEqual(window_frames([.106,.201], 30, 100), (3,7))
        for bad in ([.2,.1],[-1,.2],[0,9],[True,1]):
            with self.assertRaises(ValueError):
                window_frames(bad,30,100)
        with patch("modnet_matte.presentation_times", side_effect=[[0,.033333,.066667,.1,.133333],[0,.033]]):
            verify_mask_clock("plate", "mask", 2, source_start=2)
        with patch("modnet_matte.presentation_times", side_effect=[[0,.033333,.066667,.1],[0,.066]]):
            with self.assertRaisesRegex(RuntimeError, "presentation"):
                verify_mask_clock("plate", "mask", 2, source_start=2)

    def test_static_edge_is_damped_and_fast_motion_uses_current_alpha(self):
        import numpy as np
        last = np.array([[.45,.45,.8,.03]], dtype=np.float32)
        now = np.array([[.49,.49,.3,0]], dtype=np.float32)
        rgb = np.zeros((1,4,3), dtype=np.uint8)
        previous_rgb = rgb.copy()
        previous_rgb[0,1] = 100
        result = stabilize_alpha(now, rgb, (last, previous_rgb))
        self.assertTrue(last[0,0] < result[0,0] < now[0,0])
        np.testing.assert_array_equal(now[:,1:], result[:,1:])
        np.testing.assert_array_equal(now, stabilize_alpha(now,rgb,None))

    def test_bad_model_checksum_stops_before_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory) / "model.onnx"
            model.write_bytes(b"altered")
            with patch.dict(os.environ, AMV_MODNET_MODEL=str(model), AMV_MODNET_SHA256="0" * 64):
                with self.assertRaisesRegex(ValueError, "matching local ONNX"):
                    worker(Path("source.mp4"), Path(directory) / "mask.webm")
            self.assertFalse((Path(directory) / "mask.webm").exists())

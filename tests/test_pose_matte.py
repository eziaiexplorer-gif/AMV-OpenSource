import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from continuous_tracking import pose_consensus

class PoseMatteTests(unittest.TestCase):
    def test_frame_local_suppression_and_recovery_require_observed_hand(self):
        import numpy as np
        try:
            import cv2
        except ImportError:
            self.skipTest("Install the project's optional tracking environment to execute real matte operators.")
        old=np.ones((96,96),np.float32)
        body=np.zeros_like(old)
        old[28:68,28:68]=0
        body[28:68,28:68]=1
        hand=dict(landmarks=[[.3,.3,0],[.7,.3,0],[.7,.7,0],[.3,.7,0]])
        actual=pose_consensus(old,body,[hand])
        self.assertEqual(actual[4,4],0)
        self.assertGreater(actual[48,48],.99)
        self.assertEqual(pose_consensus(old,body,[])[48,48],0)
        self.assertIs(pose_consensus(old,None,[]),old)

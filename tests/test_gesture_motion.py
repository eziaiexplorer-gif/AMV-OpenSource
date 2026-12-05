import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from talking_head_shots import caption_pages, gesture_motion


class DirectedPerformance(unittest.TestCase):
    def fixture(self, fps=60):
        event = dict(id="up", hands=["Left"], type="POINT_UP", anchor="indexTip", onset=.2,end=.6)
        samples = []
        for f in range(fps):
            tip=[.25,.32+abs(f/fps-.4)]
            samples.append(dict(time=f/fps,hands=[dict(id="Left",indexTip=tip,wrist=[.3,.65],handednessConfidence=.99),
                dict(id="Right",indexTip=[.8,.2],wrist=[.8,.7],handednessConfidence=.99)]))
        t=dict(fps=fps,tracking=dict(sourceFps=fps,frames=samples,gestureEvents=[event],
            timeMapDigest='a'*64,mediaDigest='b'*64),talkingHead=dict(ffmpegProcessing=dict(timeMap=[
                dict(sourceStart=1,sourceEnd=2,outputStart=0)])))
        match=dict(anchor="indexTip",type="POINT_UP",hand="Left",minConfidence=.85,source=[1.1,1.8],
            timeMapDigest='a'*64,mediaDigest='b'*64)
        return dict(target="pin",phase="apex",offset=[0,-.13],hold_ms=100,match=match),dict(startFrame=round(.1*fps),endFrame=round(.8*fps)),t

    def test_phase_clock_and_pin_release_at_two_rates(self):
        for fps in (30,60):
            opts,cue,t=self.fixture(fps)
            action=gesture_motion(opts,cue,t)
            self.assertTrue(action['enabled'])
            self.assertEqual([action[k] for k in ('onsetFrame','triggerFrame','releaseFrame','endFrame')],
                             [round(i*fps) for i in (.2,.4,.6,.7)])
            self.assertEqual(action['pinnedAnchor'], [.25,.32])

    def test_track_loss_stops_follow_and_digests_and_cut_reject_stale_action(self):
        opts,cue,t=self.fixture()
        opts.update(hold_ms=0,target='follow',phase='onset')
        t['tracking']['frames'][25]['hands']=[]
        self.assertEqual(gesture_motion(opts,cue,t)['endFrame'],25)
        t['tracking']['timeMapDigest']='f'*64
        self.assertFalse(gesture_motion(opts,cue,t)['enabled'])
        t['tracking']['timeMapDigest']='a'*64
        t['talkingHead']['ffmpegProcessing']['timeMap'][0]['sourceEnd']=1.40
        self.assertFalse(gesture_motion(opts,cue,t)['enabled'])
        opts,cue,t=self.fixture()
        cue['startFrame']=18
        opts['match']['source'][0]=1.3
        self.assertFalse(gesture_motion(opts,cue,t)['enabled'])

    def test_long_phrase_preserves_every_token_and_boundary(self):
        phrase="Potong bagian pengantar Rp1.250.000, lalu pertahankan 12,5% sisanya! Jelaskan pengambilalihan."
        pages=list(caption_pages(phrase,30,134,34))
        self.assertGreater(len(pages),1)
        self.assertEqual(' '.join(w for _,_,words in pages for w in words),phrase)
        self.assertEqual([pages[0][0],pages[-1][1]],[30,134])
        self.assertEqual([b for _,b,_ in pages[:-1]],[a for a,_,_ in pages[1:]])

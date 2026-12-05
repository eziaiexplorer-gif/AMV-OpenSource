"""Source fidelity, actual audio response, and honest continuous pose contracts."""
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audio_analysis import beat_frames, frame_envelope
from auto_corrector import normalize_input_to_timeline
from continuous_tracking import compact_tracking, decision_pose, landmark_gesture, normalized_head, smooth_head, track_video
from semantic_visual_architect import build_semantic_blueprint, detect_archetype, extract_metrics_and_numbers
from studio_reference_assets import validate_glb
from sfx_generator import selected_audio_profile
from make_glb_fixture import build_minimal_glb
from timeline_tools import retime_estimated
from visual_planner import attach_visual_plans


def planned(text, style='VS-01'):
    timeline = normalize_input_to_timeline('RONDE 1: '+text, style, '9:16')
    attach_visual_plans(timeline, build_semantic_blueprint(timeline, style))
    return timeline, timeline['scenes'][0]['visualPlan']


class VisualPlanningTests(unittest.TestCase):
    def test_topic_selects_different_objects(self):
        for text, domain, kinds in [
            ('Kopi dari grinder masuk cangkir.', 'coffee', {'cup','grinder'}),
            ('Server dan router mengirim data melalui jaringan.', 'network', {'server','network'}),
            ('Sepatu memakai lapisan sol dan busa.', 'footwear', {'shoe','layers'}),
        ]:
            _, plan = planned(text)
            self.assertEqual(plan['domain'], domain)
            self.assertEqual({obj['kind'] for obj in plan['objects']}, kinds)
            for obj in plan['objects']:
                start, end = obj['sourceSpan']
                self.assertEqual(text[start:end], obj['label'])

    def test_steps_and_dates_retain_source_content(self):
        _, plan = planned('Pada tahun 1990 desa tumbuh, lalu pada tahun 2020 kota berkembang.', 'DOC-06')
        self.assertEqual(plan['years'], ['1990','2020'])
        self.assertEqual(len(plan['steps']), 2)
        self.assertEqual(extract_metrics_and_numbers(plan['sourceText']), [])
        _, currency = planned('Harga Rp2020 dan biaya Rp1990.', 'DOC-06')
        self.assertEqual(currency['years'], [])
        self.assertEqual(len(extract_metrics_and_numbers(currency['sourceText'])), 2)
        negative = extract_metrics_and_numbers('Perubahan \u221212,5%.')[0]
        self.assertEqual((negative['value'], negative['raw']), (-12.5, '\u221212,5%'))

    def test_action_cues_follow_retimed_words(self):
        timeline, plan = planned('Pertama siapkan sepatu lalu bongkar lapisan sol.')
        before = next(cue['frame'] for cue in plan['cues'] if cue['action']=='cutaway')
        retime_estimated(timeline, [20])
        attach_visual_plans(timeline, build_semantic_blueprint(timeline, 'VS-01'))
        scene = timeline['scenes'][0]
        cue = next(c for c in scene['visualPlan']['cues'] if c['action']=='cutaway')
        token = next(t for t in scene['wordTokens'] if t['word']=='bongkar')
        self.assertEqual(cue['frame'], token['animTriggerFrame'])
        self.assertGreater(cue['frame'], before)
        self.assertEqual(scene['narration'][slice(*cue['sourceSpan'])], cue['keyword'])

    def test_no_keyword_does_not_invent_animation_cues_or_facts(self):
        _, plan = planned('Pembahasan singkat mengenai rancangan ini.')
        self.assertEqual(plan['cues'], [])
        self.assertEqual(plan['domain'], 'general')
        self.assertEqual(plan['objects'][0]['kind'], 'document')
        self.assertTrue(plan['illustrative'])

    def test_audio_envelope_uses_actual_pcm_energy(self):
        with tempfile.TemporaryDirectory() as tmp:
            filename = Path(tmp)/'signal.wav'
            values = [0]*1000 + [round(6000*math.sin(i*.2)) for i in range(1000)]
            with wave.open(str(filename),'wb') as audio:
                audio.setparams((1,2,2000,len(values),'NONE','not compressed'))
                audio.writeframes(struct.pack('<2000h',*values))
            levels = frame_envelope(filename, 10, 10)
            self.assertEqual(levels[:5], [0]*5)
            self.assertTrue(all(.5 < level <= 1 for level in levels[5:]))

    def test_character_actions_follow_word_times_and_ignore_negation(self):
        timeline, plan = planned("Ia berjalan, lalu melompat. Jangan melambai.", "D7")
        words = timeline["scenes"][0]["wordTokens"]
        self.assertEqual(plan["characterBeats"], [
            {"action": "walk", "frame": words[1]["startFrame"]},
            {"action": "jump", "frame": words[3]["startFrame"]},
        ])

    def test_auto_selects_characters_from_explicit_style_language(self):
        self.assertEqual(detect_archetype("Animasi stickman melompat")["id"], "D7")
        self.assertEqual(detect_archetype("Animasi karakter 2D melambai")["id"], "D8")
        self.assertEqual(detect_archetype("Karakter bahan sepatu", "D2")["id"], "D2")

    def test_character_expressions_follow_words_without_cueing_denied_emotions(self):
        timeline, plan = planned("Fokus, kaget, lalu tersenyum. Ia tidak marah.", "D7")
        words = timeline["scenes"][0]["wordTokens"]
        self.assertEqual(plan["characterExpressions"], [
            {"expression": "focused", "frame": words[0]["startFrame"]},
            {"expression": "surprised", "frame": words[1]["startFrame"]},
            {"expression": "happy", "frame": words[3]["startFrame"]},
        ])

    def test_english_motion_and_expression_words_are_playable(self):
        _, plan = planned("The stickman runs, then jumps and smiles.", "D7")
        self.assertEqual([cue["action"] for cue in plan["characterBeats"]], ["run", "jump"])
        self.assertEqual([cue["expression"] for cue in plan["characterExpressions"]], ["happy"])

    def test_audio_profiles_can_override_the_style_default(self):
        timeline = {"stylePreset": "D4", "audioMode": "sfx"}
        self.assertEqual(selected_audio_profile(timeline), "rhythmic")
        self.assertEqual(selected_audio_profile({**timeline, "audioMode": "narration"}), "studio")
        self.assertEqual(selected_audio_profile({**timeline, "audioProfile": "minimal"}), "minimal")
        with self.assertRaises(ValueError):
            selected_audio_profile({**timeline, "audioProfile": "unrecognized"})

    def test_reference_styles_are_distinct_and_explicit(self):
        styles = [detect_archetype("", f"d{index}") for index in range(1, 7)]
        self.assertEqual([style["id"] for style in styles], [f"D{index}" for index in range(1, 7)])
        self.assertEqual(len({style["layoutMode"] for style in styles}), 6)
        self.assertEqual(detect_archetype("Partikel dan shader")["id"], "SHADER-10")

    def test_audio_impulses_require_onsets(self):
        levels = [.10] * 90
        levels[20:25] = [.65, .95, .82, .4, .12]
        levels[60:65] = [.42, .52, .43, .2, .12]
        self.assertEqual(beat_frames(levels, 60), [20, 60])
        self.assertEqual(beat_frames([.5] * 90, 60), [])

    def test_diagram_preserves_formula_and_uses_retimed_word(self):
        timeline, plan = planned('Baca data; kemudian hitung `E = mc²`; lalu kirim hasil.', 'D5')
        self.assertEqual([step["label"] for step in plan["diagramSteps"]], ["Baca data", "hitung", "kirim hasil"])
        self.assertEqual(plan["diagramSteps"][1]["detail"], "E = mc²")
        retime_estimated(timeline, [20])
        blueprint = build_semantic_blueprint(timeline, "D5")
        steps = blueprint["scenes"][0]["visualPlan"]["diagramSteps"]
        word = next(word for word in timeline["scenes"][0]["wordTokens"] if word["word"] == "hitung")
        self.assertEqual(steps[1]["startFrame"], word["startFrame"])
        self.assertEqual(blueprint["scenes"][0]["detectedMetrics"], [])

    def test_glb_accepts_embedded_data_and_blocks_external_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "model.glb"
            build_minimal_glb(model)
            validate_glb(model)
            data = json.dumps({"asset": {"version": "2.0"}, "images": [{"uri": "image.png"}]}).encode()
            model.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 20 + len(data), len(data), b"JSON") + data)
            with self.assertRaisesRegex(ValueError, "must be embedded"):
                validate_glb(model)


class PoseContractsTests(unittest.TestCase):
    def test_head_box_clips_to_actual_image_and_cannot_invent_missing_head(self):
        head = normalized_head([-.1,.2,.3,.4], .82)
        self.assertEqual(head['box'], [0,.2,.2,.4])
        self.assertIsNone(normalized_head([1.2,.2,.1,.1], .9))
        self.assertIsNone(smooth_head(None, head))
        self.assertIsNone(normalized_head([.1,.2,.2,.3], None)['confidence'])

    def test_landmark_geometry_describes_observed_fingers(self):
        def hand(extended):
            points = [[0,0,0] for _ in range(21)]
            for i,(base,pip,tip) in enumerate(((5,6,8),(9,10,12),(13,14,16),(17,18,20))):
                x = -.15+i*.1
                points[base] = [x,-.2,0]
                points[pip] = [x,-.4,0]
                points[tip] = [x,-.9 if i in extended else -.15,0]
            return points
        self.assertEqual(landmark_gesture(hand({0})), 'POINT_UP')
        downward = hand({0}); downward[8] = [-.15,.9,0]
        self.assertEqual(landmark_gesture(downward), 'POINT_DOWN')
        self.assertEqual(landmark_gesture(hand({0,1,2,3})), 'OPEN_PALM')
        self.assertEqual(landmark_gesture(hand(set())), 'FIST')
        self.assertEqual(landmark_gesture([]), 'UNKNOWN')
        points = hand({0}); points[8][0] = float('nan')
        self.assertEqual(landmark_gesture(points), 'UNKNOWN')

    def test_missing_pose_has_no_keyword_or_fixed_position_fallback(self):
        self.assertIsNone(decision_pose({'frames':[]}, 0)['headTrack'])
        missing = decision_pose({'backend':'mediapipe','frames':[{'time':0,'head':None,'hands':[]}]}, 0)
        self.assertEqual(missing['cvSource'], 'NO_DETECTION')
        self.assertEqual(missing['gestureTrigger']['type'], 'NONE')

    def test_compact_payload_keeps_every_frame_and_measured_anchors(self):
        payload = {'backend':'mediapipe','frames':[{'time':i/30,'head':None,'hands':[
            {'id':'Left','palm':[i/100,.4],'landmarks':[[0,0,0]]*21}]} for i in range(30)]}
        compact = compact_tracking(payload)
        self.assertEqual(len(compact['frames']), 30)
        self.assertEqual(compact['frames'][-1]['hands'][0]['palm'], [.29,.4])
        self.assertNotIn('landmarks', compact['frames'][0]['hands'][0])
        self.assertIn('landmarks', payload['frames'][0]['hands'][0])

    def test_invalid_backend_and_processing_size_fail_explicitly(self):
        with self.assertRaises(ValueError): track_video('unused', backend='fake')
        with self.assertRaises(ValueError): track_video('unused', max_width=10)
        with self.assertRaisesRegex(ValueError, 'requires MediaPipe'):
            track_video('unused', backend='opencv', foreground_mask='mask.mp4')


@unittest.skipUnless(os.getenv('AMV_TRACKING_PYTHON') and os.getenv('AMV_HAND_FIXTURE') and os.getenv('AMV_FACE_FIXTURE'),
                     'Real CV integration requires an installed tracking worker and local hand/face fixtures.')
class RealTrackingTests(unittest.TestCase):
    def test_real_hand_landmarks_are_continuous_and_move(self):
        result = track_video(os.environ['AMV_HAND_FIXTURE'], 'mediapipe', os.environ['AMV_TRACKING_PYTHON'])
        self.assertEqual(result['processedFrames'], 325)
        self.assertGreater(result['handDetectedFrames'], 300)
        hands = [hand for f in result['frames'] for hand in f['hands']]
        self.assertTrue(all(len(h['landmarks']) == 21 for h in hands))
        # The ASL fixture holds its wrist roughly still while fingers move.
        xs = [h['indexTip'][0] for h in hands]
        self.assertGreater(max(xs)-min(xs), .2)
        self.assertEqual(result['faceDetectedFrames'], 0, 'A hand-only clip must not produce face overlays')
        self.assertTrue(all(b['time'] > a['time'] for a,b in zip(result['frames'],result['frames'][1:])))

    def test_moving_face_is_tracked_and_disappears_when_source_is_blank(self):
        result = track_video(os.environ['AMV_FACE_FIXTURE'], 'mediapipe', os.environ['AMV_TRACKING_PYTHON'])
        self.assertEqual(result['processedFrames'], 120)
        heads = [f['head'] for f in result['frames'][:90] if f['head']]
        self.assertGreater(len(heads), 70)
        self.assertGreater(max(h['center'][0] for h in heads)-min(h['center'][0] for h in heads), .1)
        self.assertTrue(all(f['head'] is None for f in result['frames'][100:]))
        self.assertEqual(result['handDetectedFrames'], 0)


if __name__ == '__main__': unittest.main()

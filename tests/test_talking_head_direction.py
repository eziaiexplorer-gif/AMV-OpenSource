import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from talking_head_shots import direct_beat
from talking_head_auto_editor import speech_intervals, choreograph_talking_head_modes


class DirectionTests(unittest.TestCase):
    def plan(self, text, **changes):
        scene = dict(narration=text, startFrame=30, endFrame=210, wordTokens=[], captionTiming="estimated")
        scene.update(changes)
        return direct_beat(scene, 60)

    def test_ambiguous_and_negated_hold(self):
        for text in ("Sekarang kita lanjut.", "Jangan pindah dari kas ke bank.", "Nobody explained the diagram."):
            d = self.plan(text)
            self.assertEqual(d["treatment"], "captions")
            self.assertEqual(d["scale"], 1)

    def test_relation_uses_only_spoken_labels(self):
        d = self.plan("Dari sensor ke layar.")
        self.assertEqual(d["labels"], ["sensor", "layar"])
        self.assertEqual(d["timing"], "estimated")
        self.assertEqual(d["scale"], 1)

    def test_pause_uses_edited_word_frames(self):
        words = [dict(word="Ingat,",startFrame=40,endFrame=58),dict(word="besok.",startFrame=82,endFrame=104)]
        d = self.plan("Ingat, besok.", wordTokens=words, captionTiming="supplied")
        self.assertEqual(d["cameraStartFrame"], 82)
        self.assertGreater(d["scale"], 1)
        self.assertEqual(d["sourceSpan"]["startFrame"], 40)

    def test_explicit_shots_disable_automatic_camera_and_graphics(self):
        scene = dict(narration="Dari sensor ke layar.", startFrame=0, endFrame=160,
                     captionTiming="estimated", wordTokens=[])
        self.assertEqual(direct_beat(scene, 60, explicit=True)["treatment"], "explicit")

    def test_director_keeps_cut_safe_evidence_and_suppresses_negated_cues(self):
        from unittest.mock import patch
        from talking_head_director import editorial_evidence

        timeline = dict(fps=60, totalFrames=240, scenes=[
            dict(narration="Dari sensor ke layar.", startFrame=0, endFrame=120, captionTiming="asr"),
            dict(narration="Selanjutnya jangan pakai animasi 3D.", startFrame=120, endFrame=240, captionTiming="asr"),
        ], talkingHead=dict(captionReview=dict(reviewStatus="unreviewed"),
            ffmpegProcessing=dict(silenceIntervalsDetected=1, timeMap=[dict(outputStart=0), dict(outputStart=2)])),
            tracking=dict(backend="mediapipe", sourceDigest="source", timeMapDigest="map", frames=[],
                gestureEvents=[dict(id="cut", type="SWIPE_LEFT", onset=1.9, end=2.1),
                               dict(id="point", type="POINT_UP", onset=2.8, end=3.1)]))
        with patch("talking_head_director.edited_audio_peaks", return_value=[30,118,160]):
            report = editorial_evidence(timeline, Path("edited.mp4"), authored=True)
        self.assertEqual(report["cutFrames"], [120])
        self.assertEqual(report["treatmentOrigin"], "supplied-shot-plan")
        a, b = report["beats"]
        self.assertEqual((a["automaticTreatment"], a["editorialCandidate"]), (None, "diagram"))
        self.assertEqual(a["energyRiseFrames"], [30])
        self.assertEqual([e["id"] for e in b["gestureCandidates"]], ["point"])
        self.assertEqual(b["topicCue"], "Selanjutnya")
        self.assertEqual(b["editorialCandidate"], "speaker")

    def test_short_relation_and_long_labels_fall_back(self):
        self.assertEqual(self.plan("Dari A ke B.", endFrame=60)["treatment"], "captions")
        self.assertEqual(self.plan("Dari A ke tujuan yang sangat panjang sekali.")["treatment"], "captions")

    def test_protect_quiet_word_at_cut(self):
        spans, _ = speech_intervals(3, "silence_start: 1\nsilence_end: 2", 0,
                                    protected=[{"start":.95,"end":1.18}])
        self.assertEqual(spans, [(0,1.18),(2,3)])

    def test_short_uncertain_word_protects_its_audio_neighborhood(self):
        word = {"start": 1.02, "end": 1.03}
        spans, _ = speech_intervals(3, "silence_start: 1\nsilence_end: 2", 0,
                                    protected=[word])
        self.assertEqual(spans, [(0, 1.25), (2, 3)])
        self.assertEqual(word, {"start": 1.02, "end": 1.03})

    def test_natural_cut_keeps_short_pause_and_pads_long_pause(self):
        from unittest.mock import patch
        from talking_head_auto_editor import run_ffmpeg_silence_removal_and_loudnorm
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        source = dict(audio=True, video={}, duration=3, fps=60)
        source["video"] = {"color_transfer": "bt709"}

        def ffmpeg(command):
            if command[-1] == "-":
                pauses = "silence_start: 1.65\nsilence_end: 2.65"
                if ":d=0.35" in command[command.index("-af") + 1]:
                    pauses = "silence_start: .40\nsilence_end: 1.0\n" + pauses
                return SimpleNamespace(stderr=pauses)
            Path(command[-1]).touch()

        with TemporaryDirectory() as tmp, patch("media_tools.run_media", side_effect=ffmpeg), \
                patch("media_tools.probe_media", return_value=dict(source, duration=2.41, video={"nb_frames": "140"})), \
                patch("talking_head_auto_editor.probe_video_file", return_value=source):
            e = run_ffmpeg_silence_removal_and_loudnorm(Path("input.mp4"), Path(tmp) / "edited.mp4", cut_style="natural")
        self.assertEqual(e["cutStyle"], "natural")
        self.assertEqual(len(e["timeMap"]), 2)
        self.assertAlmostEqual(e["timeMap"][0]["sourceEnd"], 1.816667, places=5)
        self.assertAlmostEqual(e["timeMap"][1]["sourceStart"], 2.483333, places=5)
        self.assertAlmostEqual(e["durationSeconds"], 140 / 60)

    def test_measured_gestures_hold_in_seconds_and_end_on_loss(self):
        from continuous_tracking import gesture_events
        for fps in (30, 60):
            hands = [dict(id="Left", gesture="OPEN_PALM", palm=[.2,.6]),
                     dict(id="Right", gesture="OPEN_PALM", palm=[.8,.6])]
            frames = [dict(time=i/fps, hands=hands if i < fps*.2 else []) for i in range(fps//2)]
            events = gesture_events(frames, fps)
            compare = next(e for e in events if e["type"] == "TWO_HAND_SPREAD")
            self.assertEqual(compare["hands"], ["Left", "Right"])
            self.assertAlmostEqual(compare["end"], .2)
            frames[0]["hands"] = [hands[0], hands[0]]
            self.assertFalse(gesture_events(frames[:1], fps))
        moving = [dict(time=i/60, hands=[dict(id="Left", palm=[.2,.6], gesture="OPEN_PALM",
                  palmVelocity=[0, .8] if i < 9 else [1.1, 0])]) for i in range(18)]
        self.assertEqual({e["type"] for e in gesture_events(moving, 60)}, {"OPEN_PALM", "DOWNWARD_CHOP", "SWIPE_RIGHT"})

    def test_no_transcript_or_gesture_fabrication(self):
        with self.assertRaises(ValueError):
            choreograph_talking_head_modes(" ")
        result = choreograph_talking_head_modes("Pertama periksa. Kini selesai.")
        self.assertTrue(all(d["gestureTrigger"]["type"] == "NONE" for d in result["editDecisions"]))
        self.assertTrue(all(d["cameraPunchSpring"]["scale"] == 1 for d in result["editDecisions"]))

    def test_pose_evidence_requires_stable_observation_within_edited_beat(self):
        from continuous_tracking import observed_pose
        track = {"backend":"test", "frames":[
            {"time":0, "head":None, "hands":[{"gesture":"POINT_UP"}]},
            {"time":.7, "head":None, "hands":[{"id":"Left", "stableGesture":"POINT_SIDE"}]},
            {"time":1, "head":None, "hands":[]}]}
        self.assertEqual(observed_pose(track,0,.7)["gestureTrigger"], {"type":"NONE"})
        self.assertEqual(observed_pose(track,.5,1)["gestureTrigger"]["time"], .7)
        self.assertEqual(observed_pose(track,1,2)["trackingSource"], "NO_DETECTION")

    def test_original_mix_suppresses_default_bed_and_ducks_selected_cue(self):
        import json
        import tempfile
        from make_production_fixture import wav
        from production_pipeline import produce_project
        from media_tools import run_media
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "plumbing.mp4"
            run_media(["ffmpeg","-v","error","-f","lavfi","-i","color=s=160x90:d=1",
                       "-f","lavfi","-i","sine=d=1","-c:v","libx264","-threads","1","-c:a","aac",str(source)])
            wav(root / "cue.wav", 880)
            plan = root / "plan.json"
            plan.write_text(json.dumps({"sfx":[{"start":.2,"end":.5,"file":"cue.wav","gain":.1,
                                                "rights":"local test tone","reason":"fixture onset"}]}))
            produce_project("Contoh.", root/"project", input_video=source, shot_plan=plan,
                            offline=True, tracking="none")
            mix = json.loads((root/"project/assets/audio/mix_manifest.json").read_text())
            self.assertFalse(mix["automaticBed"])
            self.assertTrue(mix["speechSidechain"])
            self.assertEqual(mix["shotSfx"][0]["startFrame"],12)
            self.assertEqual(mix["shotSfx"][0]["rights"],"local test tone")

    def test_auto_rotoscope_reports_missing_backend_and_omits_mask(self):
        from unittest.mock import patch
        from continuous_tracking import track_video
        with patch("continuous_tracking.importlib.util.find_spec", return_value=None), \
             patch("continuous_tracking.probe_media", return_value=dict(video=True, fps=30, width=320, height=180)):
            result = track_video("fixture", backend="auto", foreground_mask="unused.mp4")
            self.assertEqual(result["backend"], "none")
            self.assertTrue(any("mask" in warning for warning in result["warnings"]))
            self.assertFalse(result["frames"])

    def test_estimated_talking_head_beats_allocate_time_by_spoken_word_count(self):
        decisions = choreograph_talking_head_modes(
            "Dua kata. Satu dua tiga empat lima enam tujuh delapan.", duration_sec=10
        )["editDecisions"]
        self.assertEqual([(d["startFrame"], d["endFrame"]) for d in decisions],
                         [(0, 120), (120, 600)])


class ShotPlanVersionTests(unittest.TestCase):
    def load(self, spec, **options):
        import json
        import tempfile
        from talking_head_shots import load_shot_plan
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "shots.json"
            path.write_text(json.dumps(spec))
            timeline = {"fps": 60, "totalFrames": 240, "scenes": [{"narration":"Pakai React sekarang.",
                "captionTiming": "estimated", "wordTokens": []}], "sourceVideo": {}}
            timeline.update(options)
            return load_shot_plan(path, root, timeline)

    def treatment(self, **changes):
        return dict(dict(id="demo", mode="notebook-pip", start=.5, end=2,
                         reason="Teach the input/output relation.", sourceQuote="Pakai React sekarang."), **changes)

    def test_v2_speaker_caption_scale_has_layout_bounds(self):
        shot = self.treatment(mode="speaker", caption_scale=1.10)
        self.assertEqual(self.load({"version": 2, "treatments": [shot]})["treatments"][0]["captionScale"], 1.10)
        shot["caption_scale"] = 1.20
        with self.assertRaisesRegex(ValueError, "caption scale"):
            self.load({"version": 2, "treatments": [shot]})

    def test_v1_zoom_retains_edited_interval(self):
        result=self.load({"title":"Hook", "camera":[{"start":1,"end":3,"scale":1.08}]})
        self.assertEqual(result["camera"], [{"startFrame":60,"endFrame":180,"scale":1.08}])

    def test_v2_local_override_and_missing_mask_fallback(self):
        result=self.load({"version":2,"treatments":[self.treatment(mode="smart-roto-hook")]})
        self.assertEqual([(t["startFrame"],t["endFrame"],t["requestedMode"],t["effectiveMode"])
                          for t in result["treatments"]], [(30,120,"smart-roto-hook","clean")])
        self.assertIn("foreground mask", result["treatments"][0]["unmetPrerequisites"][0])

    def test_v2_rejects_overlap_unknown_mode_and_invalid_asset(self):
        with self.assertRaisesRegex(ValueError,"overlap"):
            self.load({"version":2, "treatments":[self.treatment(), self.treatment(id="later",start=1.5)]})
        with self.assertRaisesRegex(ValueError,"mode"):
            self.load({"version":2,"treatments":[self.treatment(mode="unknown")]})
        with self.assertRaisesRegex(ValueError,"Unknown cue asset"):
            self.load({"version":2,"treatments":[self.treatment()],
                "cues":[{"id":"diagram", "start":0, "end":1, "asset_id":"absent", "layer":"front",
                         "placement":"lower","motion":"build","sourceQuote":"Pakai React","reason":"Explain the tool."}]})

    def test_v2_broll_requires_topic_and_editorial_reason(self):
        with self.assertRaisesRegex(ValueError,"topic"):
            self.load({"version":2, "broll":[{"start":0,"end":1,"file":"absent.mp4"}]})

    def test_v2_stage_insert_uses_the_native_drawing(self):
        spec = dict(version=2, assets=[dict(id="plate", kind="native", template_id="drawing",
            rights="Original", provenance="Local art", params=dict(viewBox=[1080, 1920],
                layers=[dict(shapes=[dict(tag="rect", attrs=dict(x=0, y=0, width=1080, height=1920,
                                                                   fill="#EFEADD"))])]))],
            cues=[dict(id="screen", asset_id="plate", start=0, end=1, layer="front", placement="insert",
                       motion="build", insert_layout="stage", transition="rise", sourceQuote="Pakai React",
                       reason="Illustrate the edit as a full-bleed drawing.")])
        insert, = self.load(spec)["cues"]
        self.assertEqual((insert["insertLayout"], insert["transition"], insert["enabled"]), ("stage", "rise", True))

    def test_v2_rejects_precise_cue_from_estimated_caption_region(self):
        result=self.load({"version":2,"cues":[{"id":"diagram","start":0,"end":1,"asset_id":"process",
                     "layer":"front","placement":"lower","motion":"build","sourceQuote":"Pakai React","reason":"Explain.",
                     "timing":"word"}],"assets":[{"id":"process","kind":"native","template_id":"process",
                         "params":{"steps":["Input","Output"]},"rights":"Original","provenance":"Native fixture"}]})
        self.assertFalse(result["cues"][0]["enabled"])

    def test_v2_estimated_phrase_timing_preserves_words_and_yields_to_source_timing(self):
        spec = {"version":2, "caption_phrases":[{"start":.1,"end":1,"text":"Pakai React"},
                {"start":1.4,"end":2,"text":"sekarang."}]}
        draft = self.load(spec)["captionPhrases"]
        self.assertEqual(draft[0]["words"][0]["timestampOrigin"], "estimated")
        self.assertEqual(draft[1]["startFrame"], 84)
        self.assertFalse(self.load(spec, scenes=[{"narration":"Pakai React sekarang.",
            "captionTiming":"asr"}])["captionPhrases"])
        spec["caption_phrases"][1]["text"] = "besok."
        with self.assertRaisesRegex(ValueError,"owner"):
            self.load(spec)

    def test_directed_measured_reveal_deactivates_after_retrim(self):
        context = dict(sourceQuote="Pakai React", reason="Illustrate the instruction.")
        cue = dict(id="trigger", asset_id="drawing", start=1, end=1.5, layer="front",
                   placement="hand", motion="build", **context)
        spec = dict(version=2, treatments=[self.treatment(mode="speaker")],
                    assets=[dict(id="drawing", kind="native", template_id="drawing",
                        rights="Owned", provenance="Editable vectors",
                        params=dict(viewBox=[240,100], layers=[dict(shapes=[
                            dict(tag="circle", attrs=dict(cx=50, cy=50, r=20, fill="#ff9966"))])]))],
                    cues=[cue], gesture_bindings=[dict(cue_id="trigger", action="reveal", **context,
                        match=dict(type="POINT_UP", hand="Right", anchor="indexTip", minConfidence=.8,
                                   timeMapDigest="a"*64, mediaDigest="b"*64, source=[2,2.5]))])
        track = dict(timeMapDigest="a"*64, mediaDigest="b"*64, gestureEvents=[dict(id="gesture-004",type="POINT_UP",
            hands=["Right"],anchor="indexTip",onset=.95,end=1.6)], frames=[dict(time=1.1,hands=[
                dict(id="Right",handednessConfidence=.94)])])
        params=dict(tracking=track,talkingHead=dict(ffmpegProcessing=dict(timeMap=[
            dict(sourceStart=2,sourceEnd=3,outputStart=1,outputEnd=2)])))
        self.assertTrue(self.load(spec, **params)["gestureBindings"][0]["enabled"])
        track["timeMapDigest"] = "c"*64
        self.assertFalse(self.load(spec, **params)["gestureBindings"][0]["enabled"])

    def test_depth_requires_complete_reviewed_interval_when_review_declared(self):
        spec = dict(version=2, treatments=[self.treatment(mode="smart-roto-hook", depth_plate="retain")],
                    depth_review=[dict(start=.5,end=1.5,status="reviewed",reason="Hair and fingers inspected.")])
        opts = dict(sourceVideo=dict(foregroundMask="out/mask.webm"))
        self.assertEqual(self.load(spec,**opts)["treatments"][0]["effectiveMode"],"clean")
        spec["depth_review"][0]["end"] = 2
        treatment = self.load(spec,**opts)["treatments"][0]
        self.assertEqual((treatment["effectiveMode"],treatment["depthPlate"]),("smart-roto-hook","retain"))

    def test_depth_title_can_preserve_readable_space_above_the_crown(self):
        opts = dict(sourceVideo=dict(foregroundMask="out/mask.webm"))
        spec = dict(version=2, treatments=[self.treatment(mode="smart-roto-hook",
                    title="A readable title", depth_title_position="above-head")])
        self.assertEqual(self.load(spec, **opts)["treatments"][0]["depthTitlePosition"], "above-head")
        spec["treatments"][0]["mode"] = "speaker"
        with self.assertRaisesRegex(ValueError, "depth title"):
            self.load(spec, **opts)

    def test_close_framing_requires_explicit_crop_budget(self):
        camera=dict(start=0,end=2,keyframes=[dict(at=0,scale=1),dict(at=2,scale=1.48)])
        with self.assertRaisesRegex(ValueError,"crop limit"):
            self.load(dict(version=2,camera=[camera]))
        camera['max_scale']=1.5
        shot=self.load(dict(version=2,camera=[camera]))['camera'][0]
        self.assertEqual(shot['keyframes'][-1]['scale'],1.48)

        camera['keyframes'][-1].update(scale=1.98,anchor=[.48,.31])
        with self.assertRaisesRegex(ValueError,"crop limit"):
            self.load(dict(version=2,camera=[camera]))
        camera['max_scale']=2.05
        shot=self.load(dict(version=2,camera=[camera]))['camera'][0]
        self.assertEqual(shot['keyframes'][-1]['scale'],1.98)
        self.assertEqual(shot['keyframes'][-1]['anchor'],[.48,.31])
        camera['max_scale']=2.11
        with self.assertRaisesRegex(ValueError,"crop limit"):
            self.load(dict(version=2,camera=[camera]))

class NarrativeSequenceTests(unittest.TestCase):
    def test_linked_explanation_keeps_claim_then_illustrates_example_once(self):
        from unittest.mock import patch
        from talking_head_director import editorial_evidence
        narration = ["Mengapa ukuran berubah?", "Misalnya, cetakan kecil ini muat di saku.",
                     "Perhatikan permukaan yang ini.", "Saya lega akhirnya selesai."]
        timeline = dict(fps=30,totalFrames=240,scenes=[dict(narration=t,startFrame=i*60,
            endFrame=(i+1)*60,captionTiming="estimated") for i,t in enumerate(narration)],
            talkingHead=dict(captionReview=dict(reviewStatus="unreviewed"),
                ffmpegProcessing=dict(timeMap=[dict(outputStart=0)],silenceIntervalsDetected=0)),
            tracking=dict(backend="mediapipe",sourceDigest="a",timeMapDigest="b",frames=[],
                gestureEvents=[dict(id="casual",type="POINT_UP",onset=6.3,end=6.7)]))
        with patch("talking_head_director.edited_audio_peaks", return_value=[193]):
            beats = editorial_evidence(timeline,Path("edited.mp4"),authored=False)["beats"]
        self.assertEqual([b["editorialCandidate"] for b in beats],["typography","b-roll","speaker","speaker"])
        self.assertEqual(beats[1]["contextStartFrame"],0)
        self.assertTrue(beats[2]["decisionReason"])
        self.assertEqual(beats[3]["gestureCandidates"][0]["id"],"casual")

    def test_topic_push_needs_continuous_framing_and_returns_to_unity(self):
        from unittest.mock import patch
        from talking_head_director import speaker_draft, editorial_evidence
        fps=30
        frames=[dict(time=i/fps,head=dict(center=[.50,.35],box=[.4,.24,.2,.22]),hands=[])
                for i in range(75)]
        timeline=dict(fps=fps,totalFrames=75,scenes=[dict(narration="Berikutnya kita bahas dampaknya.",
            startFrame=0,endFrame=75,captionTiming="estimated")],tracking=dict(backend="mediapipe",
            sourceFps=fps,sourceDigest="source",timeMapDigest="map",frames=frames),
            talkingHead=dict(captionReview=dict(reviewStatus="unreviewed"),ffmpegProcessing=dict(
               timeMap=[dict(outputStart=0)],silenceIntervalsDetected=0)))
        def camera():
            with patch("talking_head_director.edited_audio_peaks",return_value=[25]):
                report=editorial_evidence(timeline,Path("fixture.mp4"),authored=False)
            return speaker_draft(timeline,report)["camera"][0]["keyframes"]
        keys=camera()
        self.assertEqual(next(k for k in camera() if k["scale"]>1)["anchor"], [.5,.35])
        self.assertTrue(any(k["frame"]==25 and k["scale"]>1 for k in keys))
        self.assertEqual([keys[0]["scale"],keys[-1]["scale"]],[1,1])
        self.assertTrue(all(k["openness"]==1 for k in keys))
        frames[28]["hands"]=[dict(indexTip=[.99,.30],palm=[.95,.4],wrist=[.91,.5])]
        self.assertTrue(all(k["scale"]==1 for k in camera()))
        frames[28]["hands"]=[]
        del frames[38:42]
        self.assertTrue(all(k["scale"]==1 for k in camera()))

    def test_accent_uses_a_unique_supplied_word_at_a_measured_attack(self):
        from talking_head_director import speaker_draft
        scene = dict(narration="Ingat ruang kosong.",startFrame=0,endFrame=75,captionTiming="supplied",
            wordTokens=[dict(word=w,startFrame=i*15,endFrame=(i+1)*15,timestampOrigin="supplied")
                        for i,w in enumerate(["Ingat","ruang","kosong."])])
        timeline = dict(fps=30,totalFrames=75,scenes=[scene])
        report = dict(beats=[dict(editorialCandidate="typography",startFrame=0,energyRiseFrames=[33])])
        def accent():
            return speaker_draft(timeline,report)["treatments"][0]["captionAccent"]
        self.assertEqual(accent(),"kosong.")
        scene["wordTokens"][2]["timestampOrigin"]="estimated"
        self.assertEqual(accent(),"Ingat")

class CutawayCompositionContractTests(unittest.TestCase):
    def test_bounded_aperture_and_speaker_headline(self):
        from talking_head_shots import compose_plan
        import copy
        timeline = dict(fps=30,totalFrames=60,scenes=[dict(narration="An example.")])
        item = dict(start=0,end=2,layout="cutaway",topic="Example",rights="Native fixture",reason="Show the action.",
                    sourceQuote="An example.",aperture_ms=200)
        plan = dict(broll=[item],treatments=[dict(start=0,end=2,id="open",mode="speaker",
                    caption_layout="headline",reason="Open on the first word.",sourceQuote="An example.")])
        base = dict(camera=[],broll=[dict(startFrame=0,endFrame=60)],sfx=[])
        compiled=compose_plan(plan,copy.deepcopy(base),timeline)
        self.assertEqual(compiled["broll"][0]["apertureFrames"],6)
        self.assertEqual(compiled["treatments"][0]["captionLayout"],"headline")
        item["layout"]="pip"
        with self.assertRaisesRegex(ValueError,"aperture"):
            compose_plan(plan,copy.deepcopy(base),timeline)
        item["layout"]="cutaway"
        base["broll"][0]["endFrame"]=12
        with self.assertRaisesRegex(ValueError,"two ramps"):
            compose_plan(plan,copy.deepcopy(base),timeline)

    def test_dialogue_mix_controls_the_effects_bus_with_bounded_values(self):
        import json
        from tempfile import TemporaryDirectory
        from talking_head_shots import load_shot_plan
        timeline = dict(fps=30,totalFrames=60,scenes=[dict(narration="An example.")])
        with TemporaryDirectory() as tmp:
            root=Path(tmp); path=root/"shot.json"
            path.write_text(json.dumps(dict(version=2,dialogue_mix=dict(sfx_trim_db=12,duck_mix=.4))))
            self.assertEqual(load_shot_plan(path,root,timeline)["dialogueMix"],dict(sfxTrimDb=12,duckMix=.4))
            path.write_text(json.dumps(dict(version=2,dialogue_mix=dict(duck_mix=1.1))))
            with self.assertRaisesRegex(ValueError,"duck"):
                load_shot_plan(path,root,timeline)


class DisplayCaptionTests(unittest.TestCase):
    def test_display_design_is_speaker_only_and_requires_a_literal_focal_word(self):
        from talking_head_shots import compose_plan
        scene = dict(narration='Seberapa penting suaranya?', startFrame=0, endFrame=90)
        timeline = dict(fps=30, totalFrames=90, scenes=[scene])
        item = dict(id='focus', start=0, end=3, mode='speaker', caption_design='display',
                    caption_accent='SUARANYA', caption_layout='headline',
                    sourceQuote=scene['narration'], reason='Set the subject of the question.')
        def compiled():
            return compose_plan({'treatments':[dict(item)]}, {'broll':[], 'sfx':[], 'camera':[]}, timeline)['treatments'][0]
        self.assertEqual(compiled()['captionDesign'], 'display')
        item['caption_accent'] = 'stale'
        with self.assertRaisesRegex(ValueError, 'spoken word'):
            compiled()
        item.update(caption_accent='penting', mode='clean')
        with self.assertRaisesRegex(ValueError, 'speaker'):
            compiled()

    def test_director_reports_editorial_selection_and_supplied_attack_separately(self):
        from talking_head_director import caption_recommendation
        scene = dict(narration='Ingat ruang kosong.', captionTiming='supplied', startFrame=0, endFrame=90,
                     wordTokens=[dict(word='kosong.', startFrame=40, endFrame=80, timestampOrigin='supplied')])
        direction = dict(treatment='phrase', labels=['Ingat ruang kosong.'])
        rec = caption_recommendation(scene, direction, 'typography', [45])
        self.assertEqual((rec['caption_accent'],rec['basis']), ('kosong.','supplied-word-energy'))
        self.assertEqual(rec['caption_layout'],'headline')
        scene['wordTokens'][0]['timestampOrigin']='estimated'
        self.assertEqual(caption_recommendation(scene,direction,'typography',[45])['basis'],'editorial-phrase')
        self.assertIsNone(caption_recommendation(scene,direction,'speaker',[45]))

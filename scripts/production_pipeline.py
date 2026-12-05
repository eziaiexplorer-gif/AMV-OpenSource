"""Shared production path used by the CLI and MCP."""
import hashlib
import json
import shutil
from pathlib import Path

from audio_analysis import update_visual_audio
from auto_corrector import audit_and_autocorrect_html, normalize_input_to_timeline
from creative_design import design_record
from media_tools import probe_media, require_media_tools
from project_output import project_output
from scene_plan import scene_overrides
from metric_numbers import number_locale as normalize_number_locale
from semantic_visual_architect import build_semantic_blueprint, resolve_style
from sfx_generator import AUDIO_PROFILES, generate_sfx_pack, uses_professional_audio, selected_audio_profile
from studio_reference_assets import THREE_CORE, copy_local_package, copy_reference_assets, missing_reference_packages, validate_glb
from studio_typography import copy_typography_assets, select_profile
from timeline_tools import (align_video_scenes, apply_scene_audio, apply_video_captions, load_caption_words,
                            load_scene_audio_manifest,
                            remap_caption_words, require_valid_timeline, retime_estimated, update_totals, validate_caption_words)


def produce_project(prompt, out_dir, *args, **options):
    with project_output(out_dir) as (root, destination):
        return _build_project(prompt, root, destination, *args, **options)


def _build_project(prompt, root, published, style=None, ratio="9:16", rounds=0, offline=False,
                    input_video=None, voiceover="none", voice=None, audio_manifest=None,
                    captions=None, tracking="auto", tracking_python=None, model_glb=None, round_seconds=None,
                    font_profile="auto", audio_profile="auto", rotoscope=False, shot_plan=None, number_locale="auto",
                    scene_plan=None, sound_plan=None, transcribe="off", transcription_python=None, cut_style="standard", matte_profile="selfie",
                    asr_backend="faster-whisper", asr_profile="original", asr_window=None, caption_highlight="auto",
                    director_draft=False, caption_reveal="phrase", tone_map="legacy", color_grade="none", matte_window=None,
                    reference_match=None, talking_head_style=None, talking_head_cues=None,
                    sound_library=None, sound_events=None, reviewed_tracking=None,
                    caption_alignment="standard"):
    from fast_produce import generate_atelier_html
    from speech_transcription import ASR_BACKENDS
    from talking_head_auto_editor import CUT_STYLES, apply_direction, choreograph_talking_head_modes
    from talking_head_color import TONE_MAPS, COLOR_GRADES
    from talking_head_styles import STYLES, build_talking_head_style, select_talking_head_style
    require_media_tools()
    number_locale = normalize_number_locale(number_locale)
    style_id = (style or "").strip().upper()
    if style_id in STYLES and style_id != "TH-05":
        if talking_head_style:
            raise ValueError("Choose one talking-head style selector.")
        talking_head_style, style = style_id, "TH-05"
    if talking_head_cues is not None and talking_head_style is None:
        talking_head_style = "auto"
    inferred_treatment = input_video and style_id in ("", "AUTO") and not any(
        (talking_head_style, shot_plan, director_draft, rotoscope, reference_match))
    if inferred_treatment:
        talking_head_style = "auto"
    if talking_head_style is not None and (not input_video or shot_plan):
        raise ValueError("Talking-head styles require --input-video. Use --talking-head-cues for authored edits within a style.")
    if audio_profile not in AUDIO_PROFILES:
        raise ValueError(f"Choose audio profile {', '.join(AUDIO_PROFILES)}.")
    if (sound_library is not None or sound_events is not None) and not uses_professional_audio(audio_profile):
        raise ValueError("A professional event sheet or library requires a professional audio profile.")
    if not isinstance(rotoscope, bool) or (rotoscope and (not input_video or
            (matte_profile not in ("modnet", "modnet-stable") and tracking not in ("auto", "mediapipe")))):
        raise ValueError("--rotoscope requires input footage and a supported matte profile.")
    if matte_profile not in ("selfie","pose-consensus","pose-flow","modnet","modnet-stable") or (matte_profile != "selfie" and not rotoscope):
        raise ValueError("Select a valid matte profile. Non-default profiles require --rotoscope.")
    if matte_window is not None and (matte_profile not in ("modnet","modnet-stable") or
            (talking_head_style is None and (not shot_plan or json.loads(Path(shot_plan).read_text("utf-8-sig")).get("version") != 2))):
        raise ValueError("A bounded matte requires MODNet and a version 2 shot plan.")
    if voiceover not in ("none", "auto", "edge", "elevenlabs"):
        raise ValueError("Unknown voiceover engine. Supply a local recording with --audio-manifest.")
    if input_video and (voiceover != "none" or audio_manifest):
        raise ValueError("Talking-head production preserves original audio; narration replacement is a separate workflow.")
    if audio_manifest and voiceover != "none":
        raise ValueError("Choose either an audio manifest or a voiceover provider.")
    if round_seconds is not None and (input_video or audio_manifest or voiceover != "none" or
                                      not isinstance(round_seconds, (int, float)) or not .5 <= round_seconds <= 120):
        raise ValueError("--round-seconds requires a motion-only project with procedural audio and .5 to 120 seconds.")
    if captions and not input_video:
        raise ValueError("--captions contains original-video word timestamps and requires --input-video.")
    if reviewed_tracking is not None and (not input_video or tracking == "none"
            or (rotoscope and matte_profile not in ("modnet", "modnet-stable"))):
        raise ValueError("--reviewed-tracking requires input footage and pose enabled. Use a separate MODNet matte when needed.")
    if reference_match is not None and not (input_video and (shot_plan or talking_head_style is not None)):
        raise ValueError("--reference-match requires --input-video and either a version 2 --shot-plan or --talking-head-style.")
    if shot_plan and not input_video:
        raise ValueError("--shot-plan requires --input-video.")
    if cut_style not in CUT_STYLES or (cut_style != "standard" and not input_video):
        raise ValueError("Choose a standard cut, or a natural cut with --input-video.")
    plan = json.loads(Path(scene_plan).read_text(encoding="utf-8-sig")) if scene_plan is not None else None
    if scene_plan is not None and not isinstance(plan, dict):
        raise ValueError("Scene plan must be a JSON object.")
    design = plan.pop("design", None) if isinstance(plan, dict) else None
    if design is not None and plan == {"version": 1}:
        plan = None
    if plan is not None and input_video:
        raise ValueError("Scene plan supports DOC-06/BENTO-07 motion projects. Use the talking-head shot plan for footage.")
    if input_video and sound_plan is not None:
        raise ValueError("--sound-plan is for motion projects. Use --shot-plan for talking-head footage.")
    if input_video and rounds:
        raise ValueError("Talking-head scenes follow transcript sentences; omit --rounds for video input.")
    if transcribe not in ("off", "auto"):
        raise ValueError("Choose --transcribe auto or off.")
    if asr_backend not in ASR_BACKENDS:
        raise ValueError(f"Unknown ASR backend: {asr_backend!r}")
    if caption_highlight not in ("auto", "phrase"):
        raise ValueError("Caption highlight must be auto or phrase.")
    if caption_reveal not in ("phrase", "word") or (caption_reveal == "word" and not input_video):
        raise ValueError("Word caption reveal requires --input-video.")
    if caption_alignment not in ("standard", "consensus") or (caption_alignment == "consensus" and not input_video):
        raise ValueError("Caption consensus requires input footage.")
    if tone_map not in TONE_MAPS or color_grade not in COLOR_GRADES or (
            (tone_map, color_grade) != ("legacy","none") and not input_video):
        raise ValueError("Choose a supported tone map and SDR grade for input footage.")
    if type(director_draft) is not bool or (director_draft and not input_video):
        raise ValueError("Director draft requires --input-video.")
    original_video = Path(input_video).resolve() if input_video else None
    source = root / "src"
    words = load_caption_words(captions) if captions else []
    protected_words = words
    origin = "supplied" if words else "estimated"
    review = {"timestampOrigin": origin, "reviewStatus": "unreviewed"}
    if original_video and transcribe == "auto" and not words:
        from speech_transcription import align_owner_words, transcribe_source, TranscriptionUnavailable
        try:
            draft = transcribe_source(original_video, source, python_executable=transcription_python, backend=asr_backend,
                                      asr_profile=asr_profile, asr_window=asr_window)
        except TranscriptionUnavailable as error:
            if not prompt.strip():
                raise
            review.update(reviewStatus="asr-unavailable", backend=asr_backend, warning=str(error))
        else:
            protected_words = validate_caption_words(draft)
            words, differences = align_owner_words(prompt, protected_words)
            origin = "asr"
            review.update(timestampOrigin=origin, reviewStatus="mismatch" if differences else "unreviewed",
                          backend=draft.get("backend", asr_backend), differences=differences, artifact="src/asr.json")
            if not prompt.strip():
                prompt = draft["text"]
    if caption_alignment == "consensus":
        if not words:
            raise ValueError("Caption consensus needs supplied or locally transcribed speech intervals.")
        from caption_alignment import refine_caption_pages
        words, audit = refine_caption_pages(words, original_video, source, origin=origin)
        review.update(consensusPages=audit, kineticTiming="estimated-with-phrase-fallback")
    if original_video and not prompt.strip():
        if words:
            prompt = " ".join(word["word"] for word in words)
        else:
            raise ValueError("Supply the video transcript or --captions words.json; spoken content must not be invented.")
    unavailable = {preset: missing for preset in ("D2", "D6")
                   if not (preset == "D2" and model_glb) and (missing := missing_reference_packages(preset))}
    archetype, style_decision = resolve_style(prompt, style, input_video=bool(input_video),
                                        model_glb=bool(model_glb), unavailable=unavailable)
    treatment_style = None
    if talking_head_style is not None:
        style_decision["talkingHeadStyle"] = select_talking_head_style(prompt, talking_head_style)
        treatment_style = style_decision["talkingHeadStyle"]["selectedStyle"]
    typography = select_profile(archetype["id"], font_profile)
    model = Path(model_glb).resolve() if model_glb else None
    if model:
        validate_glb(model)
        missing = missing_reference_packages("D2", has_model=True)
        if missing:
            raise ValueError(f"Style D2 requires {', '.join(missing)}. Run npm ci in the studio project.")
    if ratio not in ("9:16", "16:9") or not isinstance(rounds, int) or not 0 <= rounds <= 200:
        raise ValueError("Use ratio 9:16/16:9 and rounds 0..200.")
    if original_video:
        original_duration = probe_media(original_video)["duration"]
    root.mkdir(parents=True, exist_ok=True)
    source.mkdir(exist_ok=True)
    copy_reference_assets(root, archetype["id"], has_model=bool(model), legacy_fonts=False)
    timeline = normalize_input_to_timeline(prompt or "Penjelasan video utama.",
                                          archetype["id"], ratio, target_rounds=rounds)
    if plan is not None:
        scene_overrides(plan, timeline["scenes"], archetype["id"])
        timeline["scenePlan"] = plan
        if plan["version"] == 2:
            titles = {entry["round"]: entry["title"] for entry in plan["scenes"] if "title" in entry}
            for scene in timeline["scenes"]:
                if scene["round"] in titles:
                    scene.update(hookText=titles[scene["round"]], uiCardText="")
    if round_seconds is not None:
        retime_estimated(timeline, [round_seconds] * len(timeline["scenes"]))
    timeline.update(offline=bool(offline), audioMode="sfx", warnings=[])
    if model:
        local_model = root / "assets" / "models" / "assembly.glb"
        local_model.parent.mkdir(parents=True, exist_ok=True)
        if model != local_model.resolve():
            shutil.copy2(model, local_model)
        timeline["modelFile"] = local_model.relative_to(root).as_posix()
    edit_report = None
    if original_video:
        edited = root / "out" / "talking_head_edited.mp4"
        foreground_mask = root / "out" / "foreground_mask.webm" if rotoscope else None
        if any(float(w["end"]) > original_duration + .06 for w in protected_words):
            raise ValueError("Supplied captions extend past the original video.")
        edl = choreograph_talking_head_modes(prompt, input_video=original_video,
                                             edited_video_out=edited, tracking_backend=tracking,
                                             tracking_python=tracking_python,
                                             foreground_mask=None if matte_profile in ("modnet", "modnet-stable") else foreground_mask,
                                             protected_words=protected_words, cut_style=cut_style,
                                             matte_profile="selfie" if matte_profile in ("modnet", "modnet-stable") else matte_profile,
                                             **({"pose_framing": True} if treatment_style else {}),
                                             **({"reviewed_tracking": reviewed_tracking} if reviewed_tracking is not None else {}),
                                             **({"tone_map": tone_map, "color_grade": color_grade}
                                                if (tone_map, color_grade) != ("legacy","none") else {}))
        tracking_data = edl.pop("tracking")
        edit_report = edl["ffmpegProcessing"]
        tracked_frames = tracking_data.get("frames", [])
        if inferred_treatment and (not tracked_frames or
                sum(bool(frame.get("head")) for frame in tracked_frames) < .70 * len(tracked_frames)):
            treatment_style = None
            style_decision.pop("talkingHeadStyle")
        with original_video.open("rb") as media:
            source_digest = hashlib.file_digest(media, "sha256").hexdigest()
        tracking_data.update(timebase="edited", sourceDigest=source_digest, sourceCoordinateTransform="identity",
                             timeMapDigest=hashlib.sha256(json.dumps(edit_report["timeMap"], sort_keys=True).encode()).hexdigest())
        edl["trackingSummary"] = {key: value for key, value in tracking_data.items() if key != "frames"}
        (source / "tracking.json").write_text(json.dumps(tracking_data, ensure_ascii=False, separators=(',', ':')), encoding="utf-8")
        edit_report["outputVideo"] = str(published / edited.relative_to(root))
        decisions = edl["editDecisions"]
        script = "\n".join(f"RONDE {i + 1}: {d['spokenText']}" for i, d in enumerate(decisions))
        timeline = normalize_input_to_timeline(script, "TH-05", ratio)
        if words:
            for scene, decision in zip(timeline["scenes"], decisions):
                scene.update(startFrame=decision["startFrame"], endFrame=decision["endFrame"])
            update_totals(timeline)
        else:
            retime_estimated(timeline, [(d["endFrame"] - d["startFrame"]) / timeline["fps"] for d in decisions])
        video_meta = probe_media(edited)
        timeline.update(offline=bool(offline), audioMode="original", warnings=list(tracking_data.get("warnings", [])), talkingHead=edl,
                        tracking=tracking_data,
                        sourceVideo={"file": edited.relative_to(root).as_posix(),
                                     "durationSeconds": edit_report["durationSeconds"],
                                     "width": video_meta["width"], "height": video_meta["height"], "fps": video_meta["fps"]})
        if foreground_mask and matte_profile in ("modnet", "modnet-stable"):
            from modnet_matte import build_mask
            timeline["sourceVideo"]["foregroundMaskInfo"] = build_mask(
                edited, foreground_mask, stable=matte_profile == "modnet-stable",
                cuts=[part["outputStart"] for part in edit_report["timeMap"][1:]], window=matte_window)
            timeline["sourceVideo"]["foregroundMask"] = foreground_mask.relative_to(root).as_posix()
        elif foreground_mask and tracking_data["backend"] == "mediapipe":
            if not foreground_mask.is_file():
                raise RuntimeError("Segmentation worker produced no foreground mask.")
            timeline["sourceVideo"]["foregroundMask"] = foreground_mask.relative_to(root).as_posix()
            timeline["sourceVideo"]["foregroundMaskInfo"] = dict(backend="mediapipe-selfie", encoding="vp9-lossless",
                timebase="edited", fps=video_meta["fps"], frames=tracking_data["processedFrames"],
                refinement=tracking_data.get("matteRefinement", "legacy"))
        edl["sceneTiming"] = "estimated"
        edl["captionReview"] = review
        if words:
            mapped = remap_caption_words(words, edit_report["timeMap"])
            if align_video_scenes(timeline, mapped):
                edl["sceneTiming"] = origin
            else:
                timeline["warnings"].append("Caption words could not be aligned to scene boundaries; title timing is estimated.")
                if captions:
                    review["reviewStatus"] = "supplied-text-mismatch"
            apply_video_captions(timeline, mapped, origin=origin)
        else:
            timeline["warnings"].append("Recorded-video captions use estimated timing; supply --captions words.json for measured word timing.")
            if review.get("warning"):
                timeline["warnings"].append(review["warning"])
                for scene in timeline["scenes"]:
                    scene["captionHighlight"] = False
        if caption_highlight == "phrase" or caption_alignment == "consensus" or (
                director_draft and caption_highlight == "auto" and not (shot_plan or treatment_style)):
            review["highlightPolicy"] = "phrase"
            for scene in timeline["scenes"]:
                scene["captionHighlight"] = False
        from continuous_tracking import observed_pose
        from talking_head_shots import direct_beat, load_shot_plan
        if director_draft or treatment_style:
            from talking_head_director import editorial_evidence
            report = editorial_evidence(timeline, edited, authored=bool(shot_plan or talking_head_cues))
        if shot_plan:
            edl["shotPlan"] = load_shot_plan(shot_plan, root, timeline)
        elif treatment_style:
            edl["shotPlan"] = build_talking_head_style(treatment_style, root, timeline, report, talking_head_cues)
            report["treatmentOrigin"] = "style-with-authored-cues" if talking_head_cues else "production-style"
            report["productionStyle"] = treatment_style
            fallbacks = {reason for shot in edl["shotPlan"]["treatments"] for reason in shot["unmetPrerequisites"]}
            timeline["warnings"].extend(sorted(fallbacks))
        elif director_draft:
            from talking_head_director import speaker_draft
            edl["shotPlan"] = speaker_draft(timeline, report)
        if reference_match is not None:
            from reference_matching import write_reference_match
            write_reference_match(reference_match, timeline, source)
        kinetic = caption_reveal == "word" or any(t.get("captionReveal") == "word"
                    for t in edl.get("shotPlan", {}).get("treatments", []))
        if kinetic and words and origin == "asr" and caption_alignment != "consensus":
            from caption_alignment import refine_word_onsets
            refined = refine_word_onsets(mapped, edited, timeline["durationSeconds"],
                        [part["outputStart"] for part in edit_report["timeMap"][1:]])
            apply_video_captions(timeline, refined, origin=origin)
            review["kineticTiming"] = "estimated"
        if caption_alignment == "consensus" or caption_reveal == "word":
            for scene in timeline["scenes"]:
                scene["captionReveal"] = "auto" if caption_alignment == "consensus" else "word"
        if director_draft or treatment_style:
            edl["directorReport"] = "src/director.json"
        curated = edl.get("shotPlan", {}).get("version") == 2
        last_flow = []
        for scene, decision in zip(timeline["scenes"], decisions):
            start, end = scene["startFrame"], scene["endFrame"]
            direction = direct_beat(scene, timeline["fps"], explicit=bool(shot_plan) and not curated,
                                    aligned=not words or (edl["sceneTiming"] != "estimated" and not review.get("differences")))
            if direction["treatment"] == "flow" and direction["labels"] == last_flow:
                direction.update(treatment="captions", labels=[], reason="Repeated consecutive diagram.")
            last_flow = direction["labels"] if direction["treatment"] == "flow" else []
            decision.update(startFrame=start, endFrame=end,
                            **observed_pose(tracking_data, start/timeline["fps"], end/timeline["fps"]))
            apply_direction(decision, direction)
            if curated:
                overlaps = [shot for shot in edl["shotPlan"]["treatments"] if shot["startFrame"] < end and shot["endFrame"] > start]
                decision["composition"] = [dict(id=shot["id"], requestedMode=shot["requestedMode"],
                    effectiveMode=shot["effectiveMode"], unmetPrerequisites=shot["unmetPrerequisites"]) for shot in overlaps]
                if treatment_style:
                    beat = report["beats"][scene["round"]-1]
                    beat["automaticTreatment"] = None
                    beat["composition"] = decision["composition"]
                if scene["captionTiming"] == "estimated":
                    scene["captionHighlight"] = False
            title = edl.get("shotPlan", {}).get("title") or decision["aboveHeadHook"]["primarySansText"]
            scene.update(hookText=title, uiCardText="")
            decision["aboveHeadHook"]["primarySansText"] = title
        (source / "edit_decisions.json").write_text(json.dumps(edl, indent=2, ensure_ascii=False), encoding="utf-8")
    elif audio_manifest:
        load_scene_audio_manifest(timeline, root, audio_manifest)
    elif voiceover != "none":
        from elevenlabs_tts import generate_narration
        apply_scene_audio(timeline, generate_narration(timeline, root, voiceover, voice))
    if any(s.get("captionTiming") == "estimated" for s in timeline["scenes"]):
        if timeline["audioMode"] == "narration":
            timeline["warnings"].append("Some supplied narration has no word timestamps; those captions use estimated timing.")
    if any(s.get("audioFallbackUsed") for s in timeline["scenes"]):
        timeline["warnings"].append("The automatic voiceover provider used a fallback; check each scene voiceEngine before delivery.")
    require_valid_timeline(timeline)
    timeline["fontProfile"] = typography
    timeline["audioProfile"] = audio_profile
    copy_typography_assets(root, typography)
    timeline.update(numberLocale=number_locale, styleDecision=style_decision)
    blueprint = build_semantic_blueprint(timeline, preferred_style=archetype["id"])
    timeline["warnings"].extend(blueprint["metricWarnings"])
    timeline["warnings"].extend(blueprint.get("scenePlanWarnings", ()))
    from visual_planner import attach_visual_plans
    attach_visual_plans(timeline, blueprint)
    timeline["typographySystem"].pop("forbidArial", None)
    timeline["design"] = design_record(timeline, "talking-head" if original_video else "preset", design)
    timeline["design"]["observed"]["palette"] = blueprint["archetype"]["palette"]
    timeline_path, blueprint_path = source / "timeline.json", source / "visual_blueprint.json"
    blueprint_path.write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
    master = root / timeline["masterAudioFile"]
    generate_sfx_pack(root / "assets" / "sfx", timeline, master, sound_plan,
                          sound_library=sound_library, sound_events=sound_events)
    update_visual_audio(timeline, master)
    if director_draft or treatment_style:
        (root / edl["directorReport"]).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    timeline_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    script_root = Path(__file__).resolve().parent
    shutil.copy2(script_root / "smooth_physics_engine.js", source / "smooth_physics_engine.js")
    shutil.copy2(script_root / "scene_runtime.js", source / "scene_runtime.js")
    shutil.copy2(script_root / "visual_styles.js", source / "visual_styles.js")
    shutil.copy2(script_root / "tracking_runtime.js", source / "tracking_runtime.js")
    composition = timeline.get("talkingHead", {}).get("shotPlan", {})
    if composition.get("version") == 2:
        for file in ("talking_head_composition.js", "talking_head_composition.css"):
            shutil.copy2(script_root / file, source / file)
        for profile in ("editorial", "campaign", "tech", "broadcast"):
            copy_typography_assets(root, profile)
        for file in ("Caveat.woff2", "Caveat-LICENSE.txt"):
            shutil.copy2(script_root / "portfolio_assets" / "fonts" / file, root / "assets" / "fonts" / file)
        if any(asset["template"] == "edit-layers" for asset in composition["assets"].values()):
            copy_local_package(root, "three", THREE_CORE, "Talking-head edit layers")
            for file in ("authored_three.mjs", "talking_head_layers.mjs"):
                shutil.copy2(script_root / file, source / file)
    html = root / "index.html"
    html.write_text(generate_atelier_html(timeline, blueprint, offline=offline), encoding="utf-8")
    audit = audit_and_autocorrect_html(html, timeline_path)
    (source / "build_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    if audit["status"] != "PASSED":
        raise RuntimeError("Build audit failed: " + ", ".join(k for k, v in audit["checks"].items() if not v["passed"]))
    return {"version": "5.1.0", "status": "FAST_TRACK_BUILD_COMPLETE", "styleArchetype": archetype["id"],
            "styleDecision": style_decision, "numberLocale": number_locale,
            **({"talkingHeadStyle": treatment_style} if treatment_style else {}),
            "aspectRatio": ratio, "stageResolution": f"{timeline['safeZones']['width']}x{timeline['safeZones']['height']}",
            "totalFrames": timeline["totalFrames"], "durationSeconds": timeline["durationSeconds"],
            "timelinePath": str(published / timeline_path.relative_to(root)),
            **({"directorReportPath": str(published / edl["directorReport"])} if director_draft or treatment_style else {}),
            **({"referenceReportPath": str(published / "src/reference-match.json"),
                "referencePairsPath": str(published / "src/reference-pairs.json")} if reference_match is not None else {}),
            "visualBlueprintPath": str(published / blueprint_path.relative_to(root)),
            "masterAudioPath": str(published / master.relative_to(root)),
            "htmlScenePath": str(published / html.relative_to(root)), "videoEditReport": edit_report,
            "auditStatus": audit["status"], "audioMode": timeline["audioMode"],
            "fontProfile": typography,
            "audioProfile": selected_audio_profile(timeline),
            "captionTimingModes": sorted({s["captionTiming"] for s in timeline["scenes"]}),
            "tracking": {k: v for k, v in timeline.get("tracking", {}).items() if k != "frames"},
            "warnings": timeline["warnings"], "visualQaRequired": True}

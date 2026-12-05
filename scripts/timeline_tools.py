"""Timeline retiming and validation; frame ends are exclusive throughout."""
import json
import math
import re
import shutil
from fractions import Fraction
from pathlib import Path


def update_totals(timeline):
    timeline["totalFrames"] = timeline["scenes"][-1]["endFrame"]
    timeline["durationSeconds"] = timeline["totalFrames"] / timeline["fps"]


def retime_estimated(timeline, durations=None, *, include_captions=True):
    from auto_corrector import build_word_tokens, chunk_captions_by_phrase
    fps = timeline["fps"]
    cursor = 0
    if durations is not None and len(durations) != len(timeline["scenes"]):
        raise ValueError("One duration is required for each scene.")
    for index, scene in enumerate(timeline["scenes"]):
        words = len(scene.get("narration", "").split())
        seconds = durations[index] if durations is not None else max(10.0, words / 2.6 + 0.5)
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("Scene durations must be finite and positive.")
        frames = max(1, math.ceil(seconds * fps - 1e-7))
        scene.update(startFrame=cursor, endFrame=cursor + frames, round=index + 1,
                     captionTiming="estimated")
        scene["wordTokens"] = build_word_tokens(scene.get("narration", ""), cursor, cursor + frames) if include_captions else []
        scene["captionChunks"] = chunk_captions_by_phrase(scene["wordTokens"])
        cursor += frames
    update_totals(timeline)
    return timeline


def apply_scene_audio(timeline, clips):
    """Rebase provider word timestamps after measuring every audio clip."""
    from auto_corrector import build_word_tokens, chunk_captions_by_phrase
    if len(clips) != len(timeline["scenes"]):
        raise ValueError("Narration must contain one clip for every scene.")
    fps, cursor = timeline["fps"], 0
    for scene, clip in zip(timeline["scenes"], clips):
        duration = float(clip["duration"])
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Narration duration must be finite and positive.")
        end = cursor + math.ceil(duration * fps - 1e-7)
        scene.update(startFrame=cursor, endFrame=end, audioFile=clip["audioFile"])
        words = clip.get("words")
        if words:
            tokens = []
            previous = 0.0
            for index, word in enumerate(words):
                start, stop = float(word["start"]), float(word["end"])
                if not all(map(math.isfinite, (start, stop))) or start < previous or stop <= start or stop > duration + 0.06:
                    raise ValueError("Narration word timestamps are invalid or outside the audio clip.")
                sf = cursor + max(0, math.floor(start * fps))
                ef = min(end, cursor + math.ceil(stop * fps))
                if sf >= end:
                    raise ValueError("Narration word starts beyond the scene.")
                tokens.append({"id": f"w_{cursor}_{index}", "word": str(word["word"]),
                               "startFrame": sf, "endFrame": max(sf + 1, ef),
                               "animTriggerFrame": max(cursor, sf - 2),
                               **{k: word[k] for k in ("timestampOrigin","timingEvidence") if k in word}})
                previous = start
            scene["wordTokens"] = tokens
            scene["captionTiming"] = clip.get("timing", "provider")
        else:
            scene["wordTokens"] = build_word_tokens(scene["narration"], cursor, end)
            scene["captionTiming"] = "estimated"
        scene["captionChunks"] = chunk_captions_by_phrase(scene["wordTokens"])
        scene["voiceEngine"] = clip.get("engine", "supplied")
        scene["audioFallbackUsed"] = bool(clip.get("fallbackUsed"))
        cursor = end
    update_totals(timeline)
    timeline["audioMode"] = "narration"
    return timeline


def load_scene_audio_manifest(timeline, root, audio_manifest):
    from media_tools import probe_media
    manifest_path = Path(audio_manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("scenes") if isinstance(manifest, dict) else manifest
    if not isinstance(entries, list) or len(entries) != len(timeline["scenes"]):
        raise ValueError("Audio manifest must contain one entry per scene.")
    clips = []
    destination = root / "assets" / "audio" / "narration"
    destination.mkdir(parents=True, exist_ok=True)
    for index, entry in enumerate(entries, 1):
        asset = (manifest_path.parent / entry["file"]).resolve()
        meta = probe_media(asset)
        if not meta["audio"]:
            raise ValueError(f"Scene {index} narration contains no audio.")
        copied = destination / f"round_{index:03d}{asset.suffix.lower()}"
        if asset != copied.resolve():
            shutil.copy2(asset, copied)
        audio = meta["audio"]
        duration = meta["duration"]
        if audio.get("duration_ts") not in (None, "N/A") and audio.get("time_base"):
            seconds = int(audio["duration_ts"]) * Fraction(audio["time_base"])
            if seconds > 0:
                duration = float(seconds)
        clips.append({"audioFile": copied.relative_to(root).as_posix(), "duration": duration,
                      "words": entry.get("words"), "timing": "supplied"})
    apply_scene_audio(timeline, clips)


def load_caption_words(filename):
    return validate_caption_words(json.loads(Path(filename).read_text(encoding="utf-8")))


def validate_caption_words(data):
    words = data.get("words") if isinstance(data, dict) else data
    if not isinstance(words, list) or not words:
        raise ValueError("Captions must contain a nonempty words array: word, start, end (seconds).")
    previous = -1.0
    for word in words:
        try:
            start, end = float(word["start"]), float(word["end"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid caption timestamps.") from error
        if not str(word.get("word", "")).strip() or not all(map(math.isfinite, (start, end))) or start < max(0, previous) or end <= start:
            raise ValueError("Caption timestamps must be ordered, finite, and positive.")
        if "captionPage" in word and (type(word["captionPage"]) is not int or word["captionPage"] < 1):
            raise ValueError("Caption page must be a positive integer.")
        previous = start
    return words


def remap_caption_words(words, time_map):
    """Retain speech captions and move original timestamps across all cuts."""
    result = []
    for word in words:
        pieces = []
        for segment in time_map:
            start = max(float(word["start"]), segment["sourceStart"])
            end = min(float(word["end"]), segment["sourceEnd"])
            if end > start:
                pieces.append((segment["outputStart"] + start - segment["sourceStart"],
                               segment["outputStart"] + end - segment["sourceStart"]))
        if pieces:
            result.append({**word, "start": pieces[0][0], "end": pieces[-1][1]})
    return result


def apply_video_captions(timeline, words, *, origin="supplied"):
    from auto_corrector import chunk_captions_by_phrase
    fps = timeline["fps"]
    if any(w["end"] > timeline["durationSeconds"] + 1 / fps for w in words):
        raise ValueError("Caption words extend past the edited video.")
    if not words:
        raise ValueError("No caption words remain after video editing.")
    for scene in timeline["scenes"]:
        tokens = []
        for index, word in enumerate(words):
            start = max(scene["startFrame"], math.floor(word["start"] * fps))
            end = min(scene["endFrame"], math.ceil(word["end"] * fps))
            if end > start:
                token = {"id": f"w_{scene['startFrame']}_{index}", "word": word["word"],
                         "startFrame": start, "endFrame": end,
                         "animTriggerFrame": max(scene["startFrame"], start - 2)}
                if origin == "asr" or "timestampOrigin" in word:
                    token["timestampOrigin"] = word.get("timestampOrigin", origin)
                    if "timingEvidence" in word:
                        token["timingEvidence"] = word["timingEvidence"]
                if "captionPage" in word:
                    token["captionPage"] = word["captionPage"]
                tokens.append(token)
        scene["wordTokens"] = tokens
        scene["captionChunks"] = chunk_captions_by_phrase(tokens)
        scene["captionTiming"] = origin
    return timeline


def align_video_scenes(timeline, words):
    scenes = timeline["scenes"]
    tokens = [(text, word["start"]) for word in words for text in re.findall(r"[^\W_]+", word["word"].casefold())]
    phrases = [re.findall(r"[^\W_]+", scene["narration"].casefold()) for scene in scenes]
    if not all(phrases) or [text for text, _ in tokens] != [text for phrase in phrases for text in phrase]:
        return False
    boundaries = [0]
    offset = 0
    for phrase in phrases[:-1]:
        offset += len(phrase)
        boundaries.append(math.floor(tokens[offset][1] * timeline["fps"] + 1e-7))
    boundaries.append(timeline["totalFrames"])
    if any(a >= b for a, b in zip(boundaries, boundaries[1:])):
        return False
    for scene, start, end in zip(scenes, boundaries, boundaries[1:]):
        scene.update(startFrame=start, endFrame=end)
    return True


def timeline_errors(timeline):
    errors = []
    fps = timeline.get("fps", 0)
    if not isinstance(fps, int) or not 1 <= fps <= 120:
        errors.append("fps must be an integer between 1 and 120")
    scenes = timeline.get("scenes", [])
    if not isinstance(scenes, list) or not scenes:
        return errors + ["timeline has no scenes"]
    previous = 0
    for index, scene in enumerate(scenes):
        start, end = scene.get("startFrame"), scene.get("endFrame")
        if not isinstance(start, int) or not isinstance(end, int) or start != previous or end <= start:
            errors.append(f"scene {index + 1}: frames are not positive and contiguous")
            continue
        previous = end
        tokens = scene.get("wordTokens", [])
        last_start = start
        for token in tokens:
            sf, ef = token.get("startFrame", -1), token.get("endFrame", -1)
            if not start <= sf < ef <= end or sf < last_start:
                errors.append(f"scene {index + 1}: word outside scene or unordered")
            last_start = sf
        if [t for chunk in scene.get("captionChunks", []) for t in chunk.get("words", [])] != tokens:
            errors.append(f"scene {index + 1}: stale caption chunks")
        for chunk in scene.get("captionChunks", []):
            words = chunk.get("words", [])
            if not words or chunk.get("startFrame") != words[0]["startFrame"] or chunk.get("endFrame") != words[-1]["endFrame"]:
                errors.append(f"scene {index + 1}: stale caption chunk boundaries")
    if timeline.get("totalFrames") != previous:
        errors.append("totalFrames does not match scene boundaries")
    if isinstance(fps, int) and fps > 0 and abs(timeline.get("durationSeconds", 0) - previous / fps) > 1e-5:
        errors.append("durationSeconds does not match totalFrames/fps")
    return errors


def require_valid_timeline(timeline):
    errors = timeline_errors(timeline)
    if errors:
        raise ValueError("Invalid timeline: " + "; ".join(errors))
    return timeline

"""Small offline audio envelope for deterministic sound-reactive visuals."""
from array import array
import math
import sys
import wave


def frame_envelope(filename, fps, total_frames, scale=5):
    levels = []
    with wave.open(str(filename), 'rb') as audio:
        if audio.getsampwidth() != 2:
            raise ValueError('Visual audio analysis requires a 16-bit PCM master WAV.')
        rate = audio.getframerate()
        cursor = 0
        for frame in range(total_frames):
            stop = round((frame + 1) * rate / fps)
            values = array('h', audio.readframes(stop - cursor))
            if sys.byteorder != 'little':
                values.byteswap()
            rms = math.sqrt(sum(value * value for value in values) / max(1, len(values))) / 32768
            levels.append(round(min(1.0, rms * scale), 4))
            cursor = stop
    return levels


def beat_frames(envelope, fps):
    """Mark rising transients, skipping sustained levels and nearby peaks."""
    beats = []
    lookback = max(1, round(fps * .10))
    cooldown = max(1, round(fps * .20))
    for index in range(1, len(envelope)):
        if beats and index - beats[-1] < cooldown:
            continue
        level = envelope[index]
        floor = min(envelope[max(0, index - lookback):index])
        if level >= .10 and level - floor >= .035 and level - envelope[index - 1] >= .025:
            beats.append(index)
    return beats


def update_visual_audio(timeline, master):
    """Drive shader/particles from the final mix, including supplied narration."""
    style = timeline.get("stylePreset")
    if style not in ("SHADER-10", "D4"):
        return
    fps = timeline["fps"]
    envelope = frame_envelope(master, fps, timeline["totalFrames"])
    timeline["audioEnvelope"] = envelope
    if style == "D4":
        timeline["audioBeatFrames"] = beat_frames(envelope, fps)

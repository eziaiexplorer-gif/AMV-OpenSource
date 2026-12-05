"""CPU-only whisper.cpp adapter. Runtime and model are supplied locally."""
import json
from itertools import groupby
import math
from pathlib import Path
import tempfile
import wave

from media_tools import probe_media, run_media


def speech_spans(audio, duration):
    from audio_analysis import frame_envelope
    from talking_head_auto_editor import speech_from_silences

    rate = 50
    floor = 10 ** (-47 / 20)
    envelope = frame_envelope(audio, rate, math.ceil(duration*rate), scale=1)
    silences, frame = [], 0
    for quiet, bins in groupby(level < floor for level in envelope):
        end = frame + sum(1 for _ in bins)
        if quiet and end-frame >= 35:
            silences.append((frame/rate, min(end/rate, duration)))
        frame = end
    return speech_from_silences(duration, silences, breath_pad=.16)


def read_words(result, duration, *, end_padding=0):
    """Read word-wrapped CLI segments on the WAV clock, preserving punctuation."""
    words = []
    prefix, leading = [], []
    for segment in result["transcription"]:
        word = segment["text"].strip()
        if not word:
            continue
        if not any(char.isalnum() for char in word):
            if words:
                words[-1]["word"] += word
            elif leading:
                leading[-1] += word
            else:
                prefix.append(word)
            continue
        if len(word.split()) != 1:
            raise ValueError("whisper.cpp returned a phrase instead of one timestamp per word.")
        offsets = segment["offsets"]
        start, end = offsets["from"], offsets["to"]
        if type(start) is not int or type(end) is not int or not 0 <= start <= end:
            raise ValueError("whisper.cpp returned an invalid word timestamp for the source audio.")
        # Word wrapping can extend a segment to the next onset. Prefer the
        # measured lexical token end when available, so silence stays cuttable.
        timed = [token.get("offsets") for token in segment.get("tokens", [])
                 if any(char.isalnum() for char in token["text"])
                 and not token["text"].startswith("[_")]
        if timed and all(t and start <= t["from"] <= t["to"] <= end for t in timed):
            first = min(t["from"] for t in timed)
            last = max(t["to"] for t in timed)
            if first < last:
                start, end = first, last
        if start / 1000 >= duration or end / 1000 > duration + max(.020, end_padding):
            raise ValueError("whisper.cpp returned an invalid word timestamp for the source audio.")
        text = "".join(prefix) + word
        prefix.clear()
        if start == end:
            # Some wrapped lexical tokens share a single instant. Keep their
            # text in the adjacent phrase without inventing a word duration.
            if words:
                words[-1]["word"] += " " + text
                words[-1]["timestampOrigin"] = "estimated"
            else:
                leading.append(text)
            continue
        caption = dict(word=text, start=start/1000, end=min(duration, end/1000))
        if end_padding and end/1000 > duration:
            caption["timestampOrigin"] = "estimated"
        if leading:
            caption.update(word=" ".join([*leading, text]), timestampOrigin="estimated")
            leading.clear()
        words.append(caption)
    return words


def decode(source, executable, model, language, profile="original", window=None):
    filters = ["aresample=16000:async=1:first_pts=0"]
    offset = 0
    if window is not None:
        offset, end = (round(t * 16000) / 16000 for t in window)
        if offset >= end or end > probe_media(source)["duration"] + .020:
            raise ValueError("ASR window is outside the source audio or shorter than one sample.")
        filters.extend([f"atrim=start_sample={round(offset*16000)}:end_sample={round(end*16000)}",
                        "asetpts=PTS-STARTPTS"])
    if profile in ("high-pass", "speech-band", "pause-segmented"):
        filters.append("highpass=f=80")
    if profile == "speech-band":
        filters.append("lowpass=f=7300")
    with tempfile.TemporaryDirectory(prefix="amv-whisper-cpp-") as temporary:
        root = Path(temporary)
        audio, output = root / "source.wav", root / "draft"
        run_media(["ffmpeg", "-v", "error", "-nostdin", "-i", str(source), "-map", "0:a:0",
                   "-af", ",".join(filters), "-ac", "1", "-c:a", "pcm_s16le", str(audio)])
        with wave.open(str(audio), "rb") as sample:
            rate = sample.getframerate()
            duration = sample.getnframes() / rate
            spans = speech_spans(audio, duration) if profile == "pause-segmented" else [(0, duration)]
            if not spans:
                raise ValueError("No speech spans above the pause-segmented signal floor.")
            words = []
            for start, end in spans:
                lo, hi = round(start*rate), round(end*rate)
                chunk = audio
                if (lo, hi) != (0, sample.getnframes()):
                    chunk = root / "chunk.wav"
                    sample.setpos(lo)
                    with wave.open(str(chunk), "wb") as segment:
                        segment.setparams(sample.getparams())
                        segment.writeframes(sample.readframes(hi-lo))
                chunk_duration = (hi-lo)/rate
                # Whisper can report the end of its minimum two-second
                # decode window even when the actual audio is shorter.
                end_padding = max(.24, 2.0-chunk_duration) if profile == "pause-segmented" else 0
                draft, detected = decode_wave(chunk, output, executable, model, language, chunk_duration, end_padding)
                for word in draft:
                    word["start"] += offset + lo/rate
                    word["end"] += offset + lo/rate
                words.extend(draft)
    return dict(text=" ".join(word["word"] for word in words), words=words, language=detected,
                **({"speech_spans": [[round(offset+lo, 6), round(offset+hi, 6)] for lo, hi in spans]}
                   if profile == "pause-segmented" else {}))


def decode_wave(audio, output, executable, model, language, duration, end_padding):
    response = output.with_suffix(".json")
    response.unlink(missing_ok=True)
    run_media([str(executable), "--model", str(model), "--file", str(audio), "--language", language,
               "--no-gpu", "--threads", "4", "--beam-size", "5", "--max-len", "1", "--split-on-word",
               "--output-json-full", "--output-file", str(output), "--no-prints"], timeout=900)
    result = json.loads(response.read_text(encoding="utf-8"))
    if result.get("model", {}).get("multilingual") is False:
        raise ValueError("Use a multilingual whisper.cpp model for Bahasa Indonesia.")
    detected = result["result"]["language"]
    if detected != language and language != "auto":
        raise ValueError(f"whisper.cpp returned {detected!r} for the requested {language!r} transcription.")
    return read_words(result, duration, end_padding=end_padding), detected

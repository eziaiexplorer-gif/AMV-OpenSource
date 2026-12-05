"""Refine ASR onsets against local audio without claiming forced alignment."""

import argparse
from difflib import SequenceMatcher
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import wave

from audio_analysis import frame_envelope
from media_tools import run_media


CONSENSUS_EVIDENCE = "cross-model-acoustic-estimate"


def caption_pages(words):
    """Keep supplied page boundaries and form short windows for ungrouped words."""
    pages = []
    for word in words:
        if pages:
            previous = pages[-1][-1]
            explicit = "captionPage" in word or "captionPage" in previous
            same = word.get("captionPage") == previous.get("captionPage") if explicit else (
                len(pages[-1]) < 6 and word["start"]-previous["end"] < .34 and
                word["end"]-pages[-1][0]["start"] < 3.6 and not previous["word"].rstrip().endswith((".", "!", "?", ",")))
            if same:
                pages[-1].append(word)
                continue
        pages.append([word])
    return pages


def lexical(text):
    spelling = "".join(c for c in text.casefold() if c.isalnum())
    return {"gak":"nggak", "ga":"nggak", "enggak":"nggak", "pake":"pakai"}.get(spelling, spelling)


def page_points(words, result, offset):
    """Find a unique, complete lexical match, including joined spellings such as ChatGPT."""
    heard = _attention_words(result)
    wanted = [lexical(word) for word in words]
    matches = []
    for start in range(len(heard)):
        at, ticks = start, []
        for word in wanted:
            if not word or at >= len(heard) or heard[at][1] is None:
                break
            spelling = lexical(heard[at][0])
            width = 1
            if spelling != word and at+1 < len(heard) and spelling + lexical(heard[at+1][0]) == word:
                width, spelling = 2, word
            if spelling != word:
                break
            ticks.append(offset+heard[at][1]/100)
            at += width
        if len(ticks) == len(wanted):
            matches.append(ticks)
    return matches[0] if len(matches) == 1 else None


def consensus_page(page, recognizers, offset, energy_attacks):
    """Improve word slots where two lexical and acoustic hypotheses agree."""
    lo, hi = page[0]["start"], max(word["end"] for word in page)
    wording = " ".join(w["word"] for w in page).split()
    if len(wording) < 2:
        return None, "single-word-page"
    try:
        points = [page_points(wording,result,offset) for result in recognizers]
    except ValueError:
        return None, "attention-unavailable"
    if any(point is None for point in points):
        return None, "lexical-disagreement"
    base, small = points
    spread = max(abs(a-b) for a,b in zip(base,small))
    if spread > .16:
        return None, "attention-disagreement"
    anchors, attacks = [], 0
    for a, b in zip(base, small):
        # Attention points are within-word evidence. Snap to a unique nearby
        # attack when available. The small lead is still an editorial estimate.
        point = (a+b)/2-.035
        nearby = [time for time in energy_attacks if abs(time-point) <= .09]
        if nearby:
            attacks += 1
        anchors.append(nearby[0] if len(nearby) == 1 else point)
    if attacks < math.ceil(len(wording)*.60) or anchors[0] < lo-.22 or anchors[-1] > hi-.055:
        return None, "insufficient-acoustic-support"
    anchors[0] = max(lo, min(anchors[0], lo+.13))
    edges = [*anchors, hi]
    if any(b-a < .065 for a,b in zip(edges,edges[1:])):
        return None, "short-or-overlapping-slots"
    return [dict(word=word,start=round(start,6),end=round(end,6),timestampOrigin="estimated",
                 timingEvidence=CONSENSUS_EVIDENCE) for word,start,end in zip(wording,edges,edges[1:])], "word-estimate"


def level_attacks(levels):
    return [i/100 for i in range(4,len(levels)-2)
            if levels[i] >= .004 and levels[i] >= max(levels[i-3:i]) * 1.40
            and levels[i] >= min(levels[i+1:i+3]) * .76]


def consensus_runtime():
    from speech_transcription import digest_file

    cli = shutil.which(os.environ.get("AMV_WHISPER_CPP_CLI", "whisper-cli"))
    names = [("base", "AMV_WHISPER_CPP_BASE_MODEL", "AMV_WHISPER_CPP_BASE_SHA256"),
             ("small", "AMV_WHISPER_CPP_MODEL", "AMV_WHISPER_CPP_SHA256")]
    models = []
    if not cli:
        raise ValueError("Caption consensus requires the local whisper.cpp CLI.")
    for kind, model_var, checksum_var in names:
        model = Path(os.environ.get(model_var, ""))
        expected = os.environ.get(checksum_var, "").lower()
        if not model.is_file() or not expected or digest_file(model) != expected:
            raise ValueError(f"Caption consensus needs a verified {kind} model in {model_var} and {checksum_var}.")
        models.append((kind,model,expected))
    return cli, digest_file(cli), models


def refine_caption_pages(words, source, out_dir, *, origin):
    """Run two known local models on short source-clock windows and keep rejected pages."""
    from speech_transcription import digest_file, write_result

    cli, cli_digest, models = consensus_runtime()
    source_digest = digest_file(source)
    cache = Path(os.environ.get("AMV_ASR_CACHE", str(out_dir / "asr-cache")))
    result, audit = [], []
    with TemporaryDirectory(prefix="amv-caption-consensus-") as tmp:
        pcm = Path(tmp) / "dialogue.wav"
        run_media(["ffmpeg", "-v", "error", "-nostdin", "-i", str(source), "-map", "0:a:0",
            "-af", "aresample=16000:async=1:first_pts=0,highpass=f=80", "-ac", "1", "-c:a", "pcm_s16le", str(pcm)])
        with wave.open(str(pcm), "rb") as audio:
            rate, length = audio.getframerate(), audio.getnframes()
            attacks = level_attacks(frame_envelope(pcm, 100, math.ceil(length*100/rate), scale=1))
            for index, page in enumerate(caption_pages(words), 1):
                lo, hi = page[0]["start"], max(word["end"] for word in page)
                exact = origin == "supplied" and all(word.get("timestampOrigin", "supplied") == "supplied"
                            and len(word["word"].split()) == 1 for word in page)
                if exact or hi-lo > 5 or (len(page) == 1 and len(page[0]["word"].split()) == 1):
                    refined, status = None, "supplied" if exact else "phrase-kept"
                else:
                    first, last = max(0,round((lo-.30)*rate)),min(length,round((hi+.32)*rate))
                    chunk, output = Path(tmp)/"window.wav", Path(tmp)/"attention"
                    audio.setpos(first)
                    with wave.open(str(chunk),"wb") as clip:
                        clip.setparams(audio.getparams())
                        clip.writeframes(audio.readframes(last-first))
                    hypotheses = []
                    for kind, model, model_digest in models:
                        params = ["attention-v1",source_digest,first,last,cli_digest,model_digest,kind]
                        key = hashlib.sha256(json.dumps(params).encode()).hexdigest()
                        file = cache/f"attention-{key}.json"
                        if file.is_file():
                            decoded = json.loads(file.read_text(encoding="utf-8"))
                        else:
                            run_media([cli,"-m",str(model),"-f",str(chunk),"-l","id","-t","2","-bs","4",
                                       "-ng","-nfa","-dtw",kind,"-ojf","-of",str(output),"-np"],timeout=150)
                            decoded = json.loads(output.with_suffix(".json").read_text(encoding="utf-8"))
                            write_result(file, decoded)
                        if (decoded["result"]["language"] != "id" or decoded["model"].get("type") != kind
                                or decoded["model"].get("multilingual") is not True):
                            raise ValueError("Caption consensus requires the declared multilingual Base and Small models.")
                        hypotheses.append(decoded)
                    refined, status = consensus_page(page, hypotheses, first/rate, attacks)
                    if refined and result and refined[0]["start"] < result[-1]["end"]:
                        refined, status = None, "neighboring-page-overlap"
                kept = refined or page
                if not refined and not exact:
                    kept = [{**word,"timestampOrigin":"estimated"} for word in page]
                result.extend(dict(word,captionPage=index) for word in kept)
                audit.append(dict(page=index, status=status, lexicalWords=len(" ".join(w["word"] for w in page).split())))
    return result, audit


def refine_word_onsets(words, plate, duration, cut_times=()):
    rate = 100
    with TemporaryDirectory(prefix="amv-caption-align-") as tmp:
        pcm = Path(tmp) / "speech.wav"
        run_media(["ffmpeg", "-v", "error", "-nostdin", "-i", str(plate), "-map", "0:a:0",
                   "-af", "highpass=f=80", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(pcm)])
        levels = frame_envelope(pcm, rate, math.ceil(duration*rate), scale=1)
    ordered = sorted(levels)
    floor = max(.003, ordered[len(ordered)//10] * 2.5)
    onsets = [i/rate for i in range(4, len(levels)-2)
              if max(levels[i-4:i]) < floor and min(levels[i:i+3]) >= floor
              and all(abs(i/rate-cut) > .03 for cut in cut_times)]
    result = []
    for index, word in enumerate(words):
        start, end = word["start"], word["end"]
        previous = result[-1]["start"] if index else -.02
        following = words[index+1]["start"] if index+1 < len(words) else duration
        max_shift = .36 if not index else .13
        candidates = [t for t in onsets if abs(t-start) <= max_shift and
                      previous+.02 <= t <= min(end, following)-.02
                      and not any(min(t, start) < cut <= max(t, start) for cut in cut_times)]
        shifted = len(candidates) == 1 and len(word["word"].split()) == 1
        result.append(dict(word, start=candidates[0] if shifted else start, timestampOrigin="estimated",
                           timingEvidence="acoustic-onset-estimate" if shifted else "asr-estimate"))
    return result


def _attention_words(result):
    """Return normalized Whisper words and their first lexical subtoken's attention point."""
    words = []
    for segment in result["transcription"]:
        current = None
        for token in segment["tokens"]:
            value = token["text"]
            spelling = "".join(c for c in value.casefold() if c.isalnum())
            if not spelling or value.startswith("[_"):
                continue
            if current is None or value[0].isspace():
                tick = token.get("t_dtw", -1)
                current = [spelling, tick if tick >= 0 else None]
                words.append(current)
            else:
                current[0] += spelling
    if not any(at is not None for _, at in words):
        raise ValueError("Held-out JSON has no token attention points. Use --no-flash-attn and --dtw.")
    return words


def compare_heldout_attention(baseline, candidate, whisper):
    """Compare half-open frame intervals on the same edited dialogue clock. No text in output."""
    before, after = ([w for s in timeline["scenes"] for w in s["wordTokens"]]
                     for timeline in (baseline, candidate))
    def edit_key(timeline):
        return (timeline["fps"], timeline["totalFrames"],
                timeline["talkingHead"]["ffmpegProcessing"]["timeMap"])
    if (not edit_key(baseline)[2] or edit_key(baseline) != edit_key(candidate)
            or [w["id"] for w in before] != [w["id"] for w in after]):
        raise ValueError("Comparison requires the same edit, frame rate and ordered word slots.")
    # A slot can contain a phrase. Only score it when all lexical parts match in order.
    reference = []
    spans = []
    for word in after:
        start = len(reference)
        for part in word["word"].casefold().split():
            spelling = "".join(c for c in part if c.isalnum())
            if spelling:
                reference.append(spelling)
        spans.append((start, len(reference)))
    heard = _attention_words(whisper)
    matcher = SequenceMatcher(None, reference, [word for word, _ in heard], autojunk=False)
    matches = {a+i: b+i for a,b,count in matcher.get_matching_blocks() for i in range(count)}
    anchors = []
    for slot, (start, end) in enumerate(spans):
        first = matches.get(start)
        if (end > start and first is not None and heard[first][1] is not None
                and all(matches.get(i) == first+i-start for i in range(start, end))):
            anchors.append((slot, heard[first][1]))

    fps = baseline["fps"]
    def measure(words):
        inside = sum(100*words[i]["startFrame"] <= tick*fps < 100*words[i]["endFrame"]
                     for i, tick in anchors)
        overlap = sum(max(0, a["endFrame"] - b["startFrame"]) for a,b in zip(words, words[1:]))
        return {"attentionWithinSlot": inside, "overlapFrames": overlap,
                "slotsAtMostTwoFrames": sum(w["endFrame"] - w["startFrame"] <= 2 for w in words)}
    return {"slots": len(after), "comparableSlots": len(anchors),
            "baseline": measure(before), "candidate": measure(after)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare timeline intervals against held-out, edited-clock Whisper attention.")
    for flag in ("baseline", "candidate", "heldout-whisper"):
        parser.add_argument("--" + flag, required=True, type=Path)
    args = parser.parse_args()
    timelines = [json.loads(p.read_text(encoding="utf-8"))
                 for p in (args.baseline, args.candidate, args.heldout_whisper)]
    print(json.dumps(compare_heldout_attention(*timelines), indent=2))

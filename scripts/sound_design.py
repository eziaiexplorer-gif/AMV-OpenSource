"""Validate and mix explicit motion sound cues after timeline retiming."""
from array import array
from collections import deque
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import wave

from media_tools import resolve_asset
from sound_foley import LEGACY, RATE, TEXTURES, synthesize

KINDS = {"ui", "foley", "transition", "ambience", "accent"}
CEILING = -3.2
TARGET = -14.0


def factor(db):
    return 10 ** (db / 20)


def db_field(value, low, high, name):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{name} must be finite and between {low} and {high}.")
    return value


def frame_sample(frame, fps):
    return (2 * frame * RATE + fps) // (2 * fps)


def validate_sound_plan(plan, timeline):
    required = {"version", "mode", "bedDb", "events"}
    if not isinstance(plan, dict) or required - plan.keys() or plan.keys() - required - {"sceneFrames", "professional", "direction", "profile"}:
        raise ValueError("Sound plan needs version, mode, bedDb and events.")
    if type(plan["version"]) is not int or plan["version"] != 1 or plan["mode"] not in ("contextual", "silent"):
        raise ValueError("Unsupported sound plan version or mode.")
    if not isinstance(plan["events"], list):
        raise ValueError("Sound plan events must be an array.")
    professional = plan.get("professional", False)
    if type(professional) is not bool or (professional and plan["bedDb"] is not None):
        raise ValueError("Professional sound requires a recorded bed cue or silence.")
    if (timeline.get("sourceVideo") or timeline.get("talkingHead")) and not professional:
        raise ValueError("Use the existing shot plan for talking-head sound effects.")
    bed = plan["bedDb"]
    if bed is not None:
        db_field(bed, -60, -12, "bedDb")
    if plan["mode"] == "silent" and (bed is not None or plan["events"] or timeline.get("audioMode") == "narration"):
        raise ValueError("Silent mode requires no bed, narration or events.")
    scenes = {s["round"]: s for s in timeline["scenes"]}
    frame_map = [[s["startFrame"], s["endFrame"]] for s in scenes.values()]
    if "sceneFrames" in plan and plan["sceneFrames"] != frame_map:
        raise ValueError("Sound plan sceneFrames differ from the retimed timeline.")
    fps = timeline["fps"]
    base = {"id", "scene", "action", "reason", "kind", "durationFrames", "gainDb", "fadeInMs", "fadeOutMs"}
    extras = {"startFrame", "wordId", "assetId", "file", "license", "optional", "loop", "sourceOffsetMs"}
    if professional:
        extras |= {"pan", "highpassHz", "reverse", "assetSha256"}
    ids, resolved = set(), []
    for event in plan["events"]:
        if not isinstance(event, dict) or base - event.keys() or event.keys() - base - extras:
            raise ValueError("Invalid sound event fields.")
        key = event["id"]
        if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", key) or key in ids:
            raise ValueError(f"Invalid or duplicate sound cue ID: {key!r}.")
        ids.add(key)
        if any(not isinstance(event[f], str) or not event[f].strip() for f in ("action","reason","kind")) or event["kind"] not in KINDS:
            raise ValueError(f"{key}: action, reason and a recognized kind are required.")
        if type(event["scene"]) is not int or event["scene"] not in scenes:
            raise ValueError(f"{key}: unknown scene.")
        if any(type(event.get(f, False)) is not bool for f in ("optional","loop")):
            raise ValueError(f"{key}: optional and loop must be boolean.")
        if ("assetId" in event) == ("file" in event):
            raise ValueError(f"{key}: choose one audio source.")
        if "file" in event:
            if not isinstance(event["file"], str) or not isinstance(event.get("license"), str) or not event["license"].strip():
                raise ValueError(f"{key}: a local WAV needs license/provenance.")
            offset = db_field(event.get("sourceOffsetMs",0), 0, 3600000, "sourceOffsetMs")
        else:
            if not isinstance(event["assetId"], str) or event["assetId"] not in (TEXTURES | LEGACY):
                raise ValueError(f"{key}: unknown asset.")
            if set(event) & {"license","sourceOffsetMs","loop"}:
                raise ValueError(f"{key}: source options are for supplied WAV files.")
            offset = 0
        if professional:
            db_field(event.get("pan", 0), -1, 1, "pan")
            db_field(event.get("highpassHz", 0), 0, 1000, "highpassHz")
            if type(event.get("reverse", False)) is not bool:
                raise ValueError("reverse must be boolean.")
            digest = event.get("assetSha256")
            if "file" in event and (not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
                raise ValueError("Professional WAV cues need a verified digest.")
        if ("startFrame" in event) == ("wordId" in event):
            raise ValueError(f"{key}: choose exactly one frame or word anchor.")
        scene = scenes[event["scene"]]
        if "wordId" in event:
            word = next((w for w in scene.get("wordTokens",[]) if w["id"] == event["wordId"]),None)
            if scene.get("captionTiming") not in ("supplied","provider") or word is None:
                raise ValueError(f"{key}: word anchor needs a supplied or provider-timed token.")
            start = word["startFrame"]
        else:
            if "sceneFrames" not in plan:
                raise ValueError(f"{key}: fixed frames require sceneFrames.")
            start = event["startFrame"]
        duration = event["durationFrames"]
        if (type(start) is not int or type(duration) is not int or duration <= 0
                or not scene["startFrame"] <= start < scene["endFrame"] or start+duration > timeline["totalFrames"]):
            raise ValueError(f"{key}: cue is outside its scene onset or video duration.")
        a,b = frame_sample(start,fps),frame_sample(start+duration,fps)
        fade = [round(db_field(event[k], 0, 3000, k)*RATE/1000) for k in ("fadeInMs","fadeOutMs")]
        if min(fade) < 2 or sum(fade) > b-a:
            raise ValueError(f"{key}: positive fades must fit within the cue length.")
        db_field(event["gainDb"],-60,6,"gainDb")
        resolved.append({**event,"resolvedFrame":start,"onsetSample":a,"endSample":b,
                         "sourceOffsetSample":round(offset*RATE/1000),"fadeSamples":fade})
    return resolved


def ffmpeg(args):
    return subprocess.run(["ffmpeg","-hide_banner","-nostdin",*args],
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)


def decode(path, seconds, *, wav_only=False, channels=1):
    args = ["-f","wav"] if wav_only else []
    data = ffmpeg(["-v","error","-xerror",*args,"-i",str(path),"-map","0:a:0","-t",str(seconds),
                   "-ac",str(channels),"-ar",str(RATE),"-f","f32le","-"]).stdout
    samples = array("f")
    samples.frombytes(data)
    if not samples or not all(math.isfinite(x) for x in samples):
        raise ValueError("Audio is empty or invalid.")
    return samples


def pcm(path, samples, scale=1, channels=1):
    path.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(path),"wb") as out:
        out.setparams((channels,2,RATE,0,"NONE","not compressed"))
        for offset in range(0,len(samples),RATE):
            block = array("h",(max(-32767,min(32767,round(x*scale*32767))) for x in samples[offset:offset+RATE]))
            out.writeframesraw(block.tobytes())


def measure(path):
    log = ffmpeg(["-v","info","-i",str(path),"-af","loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                  "-f","null","-"]).stderr.decode("utf-8",errors="replace")
    fields = json.JSONDecoder().raw_decode(log[log.rfind("{"):])[0]
    def numeric(key):
        value=float(fields[key])
        return value if math.isfinite(value) else None
    return {"lufs":numeric("input_i"),"truePeakDbtp":numeric("input_tp")}
def gain_targets(samples, tmp, target, ceiling, channels=1):
    peak = max(map(abs,samples),default=0.0)
    if not peak:
        return 1.0, 1.0
    pre = min(1,.8/peak)
    pcm(tmp,samples,pre,channels)
    measured = measure(tmp)
    loud, true_peak = measured["lufs"], measured["truePeakDbtp"]
    if true_peak is None:
        raise ValueError("Master contains no measurable signal.")
    headroom = ceiling - true_peak
    boost = target - loud if loud is not None else 0
    return pre * factor(min(24, boost)), pre * factor(headroom)


def voice_normalization(samples, tmp):
    return min(gain_targets(samples, tmp, -19, -5))


def peak_envelope(samples, ceiling):
    lookahead = RATE // 200
    release = 1 - math.exp(-1 / (.055 * RATE))
    peaks = deque()
    gains = array("f")
    gain = 1.0

    for index in range(len(samples) + lookahead):
        if index < len(samples):
            level = abs(samples[index])
            while peaks and peaks[-1][1] <= level:
                peaks.pop()
            peaks.append((index, level))
        if index < lookahead:
            continue
        frame = index - lookahead
        while peaks and peaks[0][0] < frame:
            peaks.popleft()
        peak = peaks[0][1] if peaks else 0.0
        limit = ceiling / peak if peak > ceiling else 1.0
        gain = min(limit, gain + (1 - gain) * release)
        gains.append(gain)
    return gains


def master_normalization(master, tmp, channels=1):
    desired, safe = gain_targets(master, tmp, TARGET, CEILING, channels)
    if desired <= safe * factor(1):
        return min(desired, safe), None

    # Apply the same lookahead envelope to the master and every stem.
    peaks = master if channels == 1 else [max(abs(a), abs(b)) for a, b in zip(master[::2], master[1::2])]
    envelope = peak_envelope(peaks, factor(CEILING) / desired)
    for i in range(len(master)):
        master[i] *= envelope[i // channels]
    return min(gain_targets(master, tmp, TARGET, CEILING, channels)), envelope


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def fit_clip(samples, count, loop):
    if len(samples) >= count:
        return samples[:count], 1, 0
    if not loop or len(samples) < RATE//32:
        raise ValueError("Source too short for the requested cue.")
    overlap = min(RATE//100, len(samples)//4)
    audio = array("f",samples)
    repeats=1
    while len(audio) < count:
        for i in range(overlap):
            blend=(i+1)/(overlap+1)
            audio[len(audio)-overlap+i] = (1-blend)*audio[len(audio)-overlap+i] + blend*samples[i]
        audio.extend(samples[overlap:overlap+count-len(audio)])
        repeats+=1
    return audio, repeats, overlap


def load_clip(cue, plan_dir, destination):
    count=cue["endSample"]-cue["onsetSample"]
    if "assetId" in cue:
        seed=int.from_bytes(hashlib.sha256(cue["id"].encode()).digest()[:8],"big")
        samples=synthesize(cue["assetId"],count,seed)
        clip, repeats, overlap=fit_clip(samples,count,False)
        pcm(destination,clip)
        license="Local procedural audio from AMV toolkit (MIT)"
    else:
        relative=Path(cue["file"])
        if relative.is_absolute() or relative.drive or ".." in relative.parts or relative.suffix.lower()!=".wav":
            raise ValueError("Sound sources must be relative WAV files inside the plan directory.")
        source=resolve_asset(plan_dir,relative)
        license=cue["license"]
        try:
            if not source.is_file():
                raise ValueError("Missing local WAV.")
            if "assetSha256" in cue and sha(source) != cue["assetSha256"]:
                raise ValueError("Verified source checksum changed.")
            offset=cue["sourceOffsetSample"]
            samples=decode(source,(offset+count)/RATE,wav_only=True)[offset:]
            clip,repeats,overlap=fit_clip(samples,count,cue.get("loop",False))
            shutil.copy2(source,destination)
        except (OSError,ValueError,subprocess.CalledProcessError) as error:
            if cue.get("optional"):
                return None, f"{type(error).__name__}: local WAV is missing, invalid or too short."
            raise ValueError(f"{cue['id']}: required WAV is missing, invalid or too short. {error}") from error
    if cue.get("reverse"):
        clip.reverse()
    cutoff = cue.get("highpassHz", 0)
    if cutoff:
        previous = filtered = 0
        pole = math.exp(-math.tau * cutoff / RATE)
        for i, value in enumerate(clip):
            filtered = pole * (filtered + value - previous)
            clip[i], previous = filtered, value
    attack,release=cue["fadeSamples"]
    gain=factor(cue["gainDb"])
    for i,sample in enumerate(clip):
        clip[i]=sample*gain*min(1,i/(attack-1),(len(clip)-1-i)/(release-1))
    if max(map(abs,clip),default=0)<1e-5:
        if cue.get("optional"):
            return None,"Local asset has no signal after trimming and fades."
        raise ValueError(f"{cue['id']}: required cue has no signal.")
    return clip,{"assetSha256":sha(destination),"license":license,"repeats":repeats,"crossfadeSamples":overlap}


def load_voice(timeline, project, length, temporary):
    voice=array("f",[0])*length
    tracks=[]
    if timeline.get("audioMode")!="narration":
        return voice,tracks,1.0
    for scene in timeline["scenes"]:
        path=resolve_asset(project,scene["audioFile"])
        a,b=(frame_sample(scene[key],timeline["fps"]) for key in ("startFrame","endFrame"))
        clip=decode(path,(b-a+1)/RATE)
        if len(clip)>b-a or max(map(abs,clip))<1e-5:
            raise ValueError("Narration exceeds its retimed scene or has no signal.")
        voice[a:a+len(clip)]=clip
        tracks.append({"file":scene["audioFile"],"sha256":sha(path),"onsetSample":a,"endSample":a+len(clip),
                       "captionTiming":scene.get("captionTiming")})
    gain = voice_normalization(voice, temporary)
    return array("f",(x*gain for x in voice)),tracks,gain


def mix_sound_plan(timeline, plan_file, out_wav):
    plan_file=Path(plan_file).resolve(strict=True)
    plan=json.loads(plan_file.read_text("utf-8-sig"))
    return mix_score(timeline, plan, out_wav, plan_file.parent)


def spatial_weights(cue, channels):
    pan = cue.get("pan", 0)
    angle = (pan + 1) * math.pi / 4
    return (1,) if channels == 1 else (math.cos(angle), math.sin(angle))


def load_aligned_audio(path, length, channels, label):
    samples = decode(path, length / RATE, channels=channels)[:length * channels]
    if len(samples) < (length - RATE // 10) * channels or max(map(abs, samples), default=0) < 1e-5:
        raise ValueError(f"{label} stem is too short or silent.")
    samples.extend(array("f", [0]) * (length * channels - len(samples)))
    return samples


def mix_score(timeline, plan, out_wav, source_dir, *, action_stem=False, base_audio=None, music=None, music_gain_db=0):
    events=validate_sound_plan(plan,timeline)
    directory=out_wav.parent
    directory.mkdir(parents=True,exist_ok=True)
    (directory/"sources").mkdir(exist_ok=True)
    length=frame_sample(timeline["totalFrames"],timeline["fps"])
    professional = plan.get("professional", False)
    channels = 2 if professional else 1
    effects = array("f", [0]) * (length * channels)
    bed = array("f", [0]) * (length * channels)
    submixes = {kind: array("f", [0]) * (length * channels) for kind in
                sorted({cue["kind"] for cue in events} & {"foley", "ambience"})} if professional else {}
    mixed,omitted,parts=[],[],[]
    for cue in events:
        asset=directory/"sources"/(cue["id"]+".wav")
        clip,details=load_clip(cue,source_dir,asset)
        if clip is None:
            asset.unlink(missing_ok=True)
            omitted.append({"id":cue["id"],"reason":details})
            continue
        start=cue["onsetSample"]
        weights = spatial_weights(cue, channels)
        submix = submixes.get(cue["kind"])
        for i, value in enumerate(clip, start):
            for channel, level in enumerate(weights):
                index = i * channels + channel
                effects[index] += value * level
                if submix is not None:
                    submix[index] += value * level
        record={**cue,**details,"assetFile":asset.relative_to(directory).as_posix()}
        mixed.append(record)
        parts.append((record,clip))
    if action_stem:
        stem = directory / "action_sfx.wav"
        peak = max(map(abs, effects))
        scale = min(1, .9/peak) if peak else 1
        pcm(stem, effects, scale)
        timeline["authoredMotion"]["actionSfx"] = dict(
            file=stem.relative_to(directory.parent.parent).as_posix(), sha256=sha(stem), gain=scale)
    with tempfile.TemporaryDirectory(prefix="amv-audio-",dir=directory) as temp:
        measurement=Path(temp)/"measurement.wav"
        if base_audio is None and professional and timeline.get("sourceVideo"):
            base_audio = resolve_asset(directory.parent.parent, timeline["sourceVideo"]["file"])
        if base_audio is not None:
            voice = load_aligned_audio(base_audio, length, channels, "Dialogue")
            tracks, voice_gain = [{"source": "supplied-base", "sha256": sha(Path(base_audio))}], 1.0
        else:
            voice, tracks, voice_gain = load_voice(timeline, directory.parent.parent, length, measurement)
        music_track = load_aligned_audio(music, length, channels, "Music") if music else None
        music_gain = factor(db_field(music_gain_db, -40, 0, "music gain"))
        duck_depth = 6 if plan.get("profile") == "dialogue-first" else 9
        bed_level=factor(plan["bedDb"]) if plan["bedDb"] is not None else 0
        attack=1-math.exp(-1/(.025*RATE))
        release=1-math.exp(-1/(.2*RATE))
        influence=0.0
        sfx_duck=array("f")
        peak_duck=0
        peaks = (max(abs(a), abs(b)) for a, b in zip(voice[::2], voice[1::2])) if base_audio is not None and channels == 2 else map(abs, voice)
        for i, signal in enumerate(peaks):
            influence+=(signal-influence)*(attack if signal>influence else release)
            amount=min(1,influence/.055)
            peak_duck=max(peak_duck,amount)
            sfx_duck.append(factor(-duck_depth*amount))
            for channel in range(channels):
                index = i * channels + channel
                effects[index] *= sfx_duck[-1]
                if music_track is not None:
                    music_track[index] *= sfx_duck[-1] * music_gain
                for track in submixes.values():
                    track[index] *= sfx_duck[-1]
            if bed_level:
                t=i/RATE
                edge=min(1,i/(RATE*.035),(length-1-i)/(RATE*.08))
                bed[i]=bed_level*edge*factor(-14*amount)*(.65*math.sin(math.tau*110*t)+.35*math.sin(math.tau*165*t))
        if channels == 2 and base_audio is None:
            voice = array("f", (sample * math.sqrt(.5) for sample in voice for _ in range(2)))
        if music_track is not None:
            submixes["music"] = music_track
        off = array("f", (a + b for a, b in zip(voice, bed)))
        if music_track is not None:
            for i, sample in enumerate(music_track):
                off[i] += sample
        master = array("f", (a + b for a, b in zip(off, effects)))
        if not professional and plan["mode"]!="silent" and max(map(abs,master),default=0)<.00001:
            raise ValueError("Contextual mix has no signal. Use silent mode for intentional silence.")
        gain, envelope = master_normalization(master, measurement, channels)
        if envelope is not None:
            for track in (voice, effects, bed, off, *submixes.values()):
                for i in range(len(track)):
                    track[i] *= envelope[i // channels]
        for name, track in (("vo", voice), ("sfx", effects), ("bed", bed), ("sfx_off", off), *submixes.items()):
            pcm(directory / (name + ".wav"), track, gain, channels)
        pcm(out_wav, master, gain, channels)
    for cue,clip in parts:
        path=directory/"cues"/(cue["id"]+".wav")
        onset = cue["onsetSample"]
        contribution = array("f", (x * sfx_duck[onset + i] for i, x in enumerate(clip)))
        if envelope is not None:
            for i in range(len(contribution)):
                contribution[i] *= envelope[onset + i]
        weights = spatial_weights(cue, channels)
        pcm(path, array("f", (sample * level for sample in contribution for level in weights)), gain, channels)
        if not any(abs(x * gain) >= 1 / 32767 for x in contribution):
            raise ValueError(f"{cue['id']}: cue is below quantized output resolution.")
        cue.update(cueStem=path.relative_to(directory).as_posix(),cueStemSha256=sha(path))
    report={"version":1,"mode":plan["mode"],"sampleRate":RATE,"channels":channels,"totalSamples":length,
            "requested":plan["events"],"resolved":events,"mixed":mixed,"omitted":omitted,
            "narrationTracks":tracks,"voiceGainDb":20*math.log10(voice_gain),
            "peakDuckDb":{"bed":14*peak_duck if plan["bedDb"] is not None or not professional else 0,"sfx":duck_depth*peak_duck},
            "targetLufs": TARGET, "masterCeilingDbtp": CEILING,
            "peakGainReductionDb": -20 * math.log10(min(envelope)) if envelope is not None else 0,
            "masterGainDb":20*math.log10(gain),"measurement":measure(out_wav),"masterSha256":sha(out_wav)}
    if professional:
        report.update(profile=plan.get("profile"), direction=plan.get("direction", []),
                      stems=["vo", "sfx", "bed", "sfx_off", *submixes],
                      musicSha256=sha(Path(music)) if music is not None else None,
                      musicGainDb=music_gain_db if music is not None else None)
    (directory/"sound-plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),"utf-8")
    (directory/"mix_manifest.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf-8")
    timeline["soundPlan"]={"version":1,"mode":plan["mode"],"manifest":"assets/audio/mix_manifest.json"}
    return str(out_wav)

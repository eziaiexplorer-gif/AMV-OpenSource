"""Offline ASR intake and source-clock caption normalization."""
import argparse
from difflib import SequenceMatcher
import hashlib
from importlib.metadata import version
import json
import math
import os
import re
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile

from timeline_tools import validate_caption_words


ASR_BACKENDS = ("faster-whisper", "whisper.cpp")
ASR_PROFILES = ("original", "high-pass", "speech-band", "pause-segmented")


class TranscriptionUnavailable(RuntimeError):
    pass


def digest_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_snapshot(local, digests, metadata):
    """Compare offline model files to a trusted Hub API response with blobs=true."""
    revision = metadata.get("sha", "")
    if metadata.get("id") != "Systran/faster-whisper-small" or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Expected a pinned official Systran/faster-whisper-small manifest.")
    files = {f["rfilename"]: f for f in metadata["siblings"]}
    for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt", "vocabulary.json", "preprocessor_config.json"):
        if name not in files and name not in digests:
            continue
        record = files.get(name, {})
        path = local / name
        if name not in digests or record.get("size") != path.stat().st_size:
            raise ValueError(f"Official snapshot file missing or size differs: {name}")
        if record.get("lfs"):
            matches = record["lfs"].get("sha256") == digests[name]
        else:
            # Git hashes a typed header before the file bytes.
            sha = hashlib.sha1(f"blob {record['size']}\0".encode())
            with path.open("rb") as src:
                for block in iter(lambda: src.read(1024*1024), b""):
                    sha.update(block)
            matches = sha.hexdigest() == record.get("blobId")
        if not matches:
            raise ValueError(f"Official snapshot checksum differs: {name}")
    return revision


def validated_result(result):
    validate_caption_words(result)
    if not isinstance(result.get("text"), str) or not result["text"].strip():
        raise ValueError("ASR returned no transcript.")
    return result


def write_result(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
    Path(output.name).replace(path)


def transcribe_source(source, out_dir, *, language="id", model="small", python_executable=None,
                      backend="faster-whisper", asr_profile="original", asr_window=None):
    if backend not in ASR_BACKENDS:
        raise ValueError(f"Unknown ASR backend: {backend!r}")
    if asr_profile not in ASR_PROFILES:
        raise ValueError(f"Unknown ASR profile: {asr_profile!r}")
    if asr_window is not None and (not isinstance(asr_window, (list, tuple)) or len(asr_window) != 2
            or any(type(t) not in (float, int) or not math.isfinite(t) for t in asr_window)
            or not 0 <= asr_window[0] < asr_window[1]):
        raise ValueError("ASR window requires increasing, finite source seconds.")
    if backend == "whisper.cpp":
        return transcribe_cpp(Path(source).resolve(strict=True), Path(out_dir), language, asr_profile, asr_window)
    if asr_profile != "original" or asr_window is not None:
        raise ValueError("ASR preprocessing and source windows currently require whisper.cpp.")
    return transcribe_faster_whisper(source, out_dir, language, model, python_executable)


def transcribe_faster_whisper(source, out_dir, language, model, python_executable):
    source, out_dir = Path(source).resolve(strict=True), Path(out_dir)
    model = os.environ.get("AMV_ASR_MODEL", model)
    destination = out_dir / "asr.json"
    if python_executable and os.path.abspath(python_executable) != os.path.abspath(sys.executable):
        result = subprocess.run([str(python_executable), str(Path(__file__).resolve()), str(source), str(out_dir),
                                 "--language", language, "--model", model], capture_output=True, text=True, timeout=900)
        if result.returncode:
            if result.returncode == 3:
                raise TranscriptionUnavailable(result.stderr.strip().splitlines()[-1])
            raise RuntimeError("Local ASR worker failed: " + result.stderr.strip()[-700:])
        return validated_result(json.loads(destination.read_text("utf-8")))

    try:
        from faster_whisper import WhisperModel
        from faster_whisper.utils import download_model
    except ImportError as error:
        raise TranscriptionUnavailable("Faster Whisper missing in the selected ASR environment.") from error
    try:
        local = Path(model) if Path(model).is_dir() else Path(download_model(model, local_files_only=True))
    except (ValueError, OSError) as error:
        raise TranscriptionUnavailable("Whisper model missing from the local cache. Supply AMV_ASR_MODEL with the model directory.") from error
    source_digest = digest_file(source)
    model_digest = {name: digest_file(local / name) for name in ("model.bin", "config.json", "tokenizer.json",
                                                                  "vocabulary.txt", "vocabulary.json", "preprocessor_config.json")
                    if (local / name).is_file()}
    if not {"model.bin", "config.json", "tokenizer.json"} <= model_digest.keys():
        raise TranscriptionUnavailable("Whisper model needs local model.bin, config.json and tokenizer.json.")
    params = {"language": language, "compute_type": "int8", "beam_size": 5, "word_timestamps": True,
              "runtime": version("faster-whisper"), "decoder": version("av"), "engine": version("ctranslate2"),
              "model_files": model_digest, "source_digest": source_digest}
    manifest = os.environ.get("AMV_ASR_MANIFEST")
    if manifest:
        params["verified_revision"] = verify_snapshot(local, model_digest, json.loads(Path(manifest).read_text()))

    def decode():
        worker = WhisperModel(str(local), device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True)
        clips, info = worker.transcribe(str(source), language=language, beam_size=5, word_timestamps=True)
        segments = list(clips)
        words = [{"word": word.word.strip(), "start": word.start, "end": word.end}
                 for clip in segments for word in (clip.words or ()) if word.word.strip() and word.end > word.start]
        return dict(text=" ".join(s.text.strip() for s in segments if s.text.strip()), words=words, language=info.language)

    revision = params.get("verified_revision", local.name if local.parent.name == "snapshots" else None)
    return cached_transcription(out_dir, "faster-whisper", Path(model).name, revision, params, decode)


def transcribe_cpp(source, out_dir, language, profile, window):
    from whisper_cpp_asr import decode

    executable = shutil.which(os.environ.get("AMV_WHISPER_CPP_CLI", "whisper-cli"))
    model = os.environ.get("AMV_WHISPER_CPP_MODEL")
    if not executable or not model or not Path(model).is_file():
        raise TranscriptionUnavailable("whisper.cpp needs a local whisper-cli and GGML model. Set "
                                       "AMV_WHISPER_CPP_CLI and AMV_WHISPER_CPP_MODEL.")
    executable, model = Path(executable).resolve(), Path(model).resolve()
    checksum = digest_file(model)
    expected = os.environ.get("AMV_WHISPER_CPP_SHA256")
    if expected is not None and expected.lower() != checksum:
        raise ValueError("whisper.cpp model checksum differs from AMV_WHISPER_CPP_SHA256.")
    params = {"backend": "whisper.cpp", "adapter_revision": 1, "language": language,
              "word_timestamps": True, "beam_size": 5, "threads": 4, "runtime_sha256": digest_file(executable),
              "model_sha256": checksum, "source_digest": digest_file(source)}
    if profile != "original" or window is not None:
        params.update(asr_profile=profile, asr_window=window)
    if profile == "pause-segmented":
        params["segmentation"] = "rms-20ms"
    return cached_transcription(out_dir, "whisper.cpp", model.name, checksum, params,
                                lambda: decode(source, executable, model, language, profile, window))


def cached_transcription(out_dir, backend, model, revision, params, decode):
    key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
    cache = Path(os.environ.get("AMV_ASR_CACHE", str(out_dir / "asr-cache"))) / f"{key}.json"
    if cache.is_file():
        result = validated_result(json.loads(cache.read_text("utf-8")))
        if result.get("cache_key") != key:
            raise ValueError("ASR cache key differs from the source or model.")
    else:
        result = validated_result(dict(decode(), backend=backend, model=model, model_revision=revision or key,
                                  timestamp_origin="asr", review_status="unreviewed",
                                  warnings=["ASR alignment is a draft until checked against the recording."],
                                  source_digest=params["source_digest"], cache_key=key, parameters=params))
        write_result(cache, result)
    # Accept Faster Whisper caches written before backend selection existed.
    result.setdefault("backend", backend)
    write_result(out_dir / "asr.json", result)
    return result


def align_owner_words(text, recognized):
    """Keep the owner's spellings. A mismatch is shown as a phrase without word highlights."""
    def lexical(word):
        return "".join(ch for ch in word.casefold() if ch.isalnum())

    words = validate_caption_words(recognized)
    if not text.strip():
        return [dict(word, timestampOrigin=word.get("timestampOrigin", "asr")) for word in words], []
    owner = text.split()
    matcher = SequenceMatcher(None, [lexical(w) for w in owner], [lexical(w["word"]) for w in words], autojunk=False)
    aligned, differences = [], []
    for action, first, last, start, end in matcher.get_opcodes():
        if action == "equal":
            aligned.extend(dict(w, word=target, timestampOrigin=w.get("timestampOrigin", "asr"))
                           for w, target in zip(words[start:end], owner[first:last]))
            continue
        supplied = " ".join(owner[first:last])
        asr = " ".join(w["word"] for w in words[start:end])
        begin = words[start]["start"] if end > start else (words[start-1]["end"] if start else 0)
        finish = words[end-1]["end"] if end > start else (words[start]["start"] if start < len(words) else begin)
        differences.append({"owner": supplied, "asr": asr, "start": begin, "end": finish})
        if supplied:
            aligned.append({"word": supplied, "start": begin, "end": finish, "timestampOrigin": "estimated"})
    # When an omitted word has no acoustic interval, keep it in an adjacent
    # phrase. Inventing a timestamp here can invert the opening or lose the tail.
    phrases, prefix = [], []
    for token in aligned:
        if token["end"] <= token["start"]:
            if phrases:
                phrases[-1]["word"] += " " + token["word"]
                phrases[-1]["timestampOrigin"] = "estimated"
            else:
                prefix.append(token["word"])
            continue
        if prefix:
            token.update(word=" ".join([*prefix, token["word"]]), timestampOrigin="estimated")
            prefix.clear()
        if phrases and token["start"] < phrases[-1]["end"]:
            previous = phrases[-1]
            previous.update(word=previous["word"] + " " + token["word"],
                            end=max(previous["end"], token["end"]), timestampOrigin="estimated")
        else:
            phrases.append(token)
    return phrases, differences


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("out_dir")
    parser.add_argument("--language", default="id")
    parser.add_argument("--model", default="small")
    parser.add_argument("--backend", choices=ASR_BACKENDS, default="faster-whisper")
    parser.add_argument("--asr-profile", choices=ASR_PROFILES, default="original")
    parser.add_argument("--asr-window", type=float, nargs=2, metavar=("START", "END"))
    args = parser.parse_args()
    try:
        transcribe_source(**vars(args))
    except TranscriptionUnavailable as error:
        print(str(error), file=sys.stderr)
        sys.exit(3)

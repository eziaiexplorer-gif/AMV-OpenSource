"""Discover candidates and validate licensed sound files for offline production."""
import argparse
from array import array
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import subprocess
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from media_tools import resolve_asset

CC = "https://creativecommons.org"
LICENSES = {
    "CC0-1.0": f"{CC}/publicdomain/zero/1.0/",
    "PDM-1.0": f"{CC}/publicdomain/mark/1.0/",
    "CC-BY-4.0": f"{CC}/licenses/by/4.0/",
}
EARSHOT_REVISION = "7a7f7c5c70d4a763a1eca4b3666af7c77e313f97"
EARSHOT_LICENSE = f"https://github.com/Leonxlnx/earshot/blob/{EARSHOT_REVISION}/README.md#licence"
SOURCE_ORDER = {"local-recorded": 0, "recorded": 1, "earshot-generated": 2}


def https(url):
    if not isinstance(url, str):
        return False
    parts = urlsplit(url)
    return parts.scheme == "https" and bool(parts.hostname) and not (parts.username or parts.password)


def validate_provenance(asset):
    required = ("id", "title", "category", "provider", "creator", "attribution", "file")
    if (any(not isinstance(asset.get(key), str) or not asset[key].strip() for key in required)
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", asset["id"])
            or not re.fullmatch(r"[a-f0-9]{64}", asset.get("sha256", ""))
            or asset.get("verification") not in ("original-source", "original-license-archive", "generator-output")
            or not all(https(asset.get(key)) for key in ("originalUrl", "evidenceUrl"))
            or asset.get("kind") not in SOURCE_ORDER
            or type(asset.get("durationSeconds")) not in (int, float)
            or not math.isfinite(asset["durationSeconds"]) or asset["durationSeconds"] <= 0
            or type(asset.get("sampleRate")) is not int or asset["sampleRate"] <= 0
            or type(asset.get("channels")) is not int or asset["channels"] not in (1, 2)
            or not isinstance(asset.get("modifications"), list)
            or not isinstance(asset.get("tags", []), list)
            or any(not isinstance(tag, str) for tag in asset.get("tags", []))):
        raise ValueError("Incomplete or invalid original-source provenance.")
    license_id = asset.get("license")
    generated = asset["kind"] == "earshot-generated"
    archive = asset["verification"] == "original-license-archive"
    if archive and (not https(asset.get("sourceFileUrl"))
                    or not re.fullmatch(r"[a-f0-9]{64}", asset.get("sourceSha256", ""))):
        raise ValueError("Archived original provenance needs a source file and digest.")
    if generated or asset["verification"] == "generator-output":
        generator = asset.get("generator", {})
        if (not generated or asset["verification"] != "generator-output"
                or not asset["id"].startswith("gen-earshot-") or not isinstance(generator, dict)
                or generator.get("revision") != EARSHOT_REVISION or generator.get("version") != "1.0.0"
                or not isinstance(generator.get("design"), str) or not generator["design"]
                or type(generator.get("seed")) is not int):
            raise ValueError("Earshot generator output requires an explicit pinned generator record.")
    license_url = EARSHOT_LICENSE if generated and license_id == "EARSHOT-OUTPUT" else LICENSES.get(license_id)
    rights = asset.get("permissions", {})
    if (license_url is None or asset.get("licenseUrl") != license_url
            or not isinstance(rights, dict) or rights.get("use") is not True or rights.get("modify") is not True):
        raise ValueError("Incompatible commercial use or modification rights.")
    name = Path(asset["file"])
    if name.is_absolute() or ".." in name.parts or name.suffix.lower() != ".wav":
        raise ValueError("Asset cache location must be a relative WAV path.")


def file_digest(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def asset_path(root, asset):
    validate_provenance(asset)
    path = resolve_asset(root, asset["file"])
    if not path.is_file() or file_digest(path) != asset["sha256"]:
        raise ValueError(f"Missing asset or checksum mismatch for {asset['id']}.")
    return path


def read_library(manifest):
    path = Path(manifest).resolve(strict=True)
    data = json.loads(path.read_text("utf-8"))
    assets = data.get("assets")
    if data.get("version") != 1 or not isinstance(assets, list):
        raise ValueError("Sound library needs version 1 and an assets array.")
    ids, digests = set(), set()
    for asset in assets:
        if not isinstance(asset, dict):
            raise ValueError("Invalid sound asset entry.")
        validate_provenance(asset)
        if asset["id"] in ids or asset["sha256"] in digests:
            raise ValueError("Duplicate sound asset ID or recording digest.")
        ids.add(asset["id"])
        digests.add(asset["sha256"])
    return path.parent, assets


def discover(query, *, category=None, seconds=None, license_ids=("cc0", "pdm", "by"), token=None):
    if (not isinstance(query, str) or not query.strip() or not set(license_ids) <= {"cc0", "pdm", "by"}
            or (seconds is not None and (not math.isfinite(seconds) or seconds <= 0))):
        raise ValueError("Openverse needs a search query, allowed licenses and positive duration.")
    params = {"q": query, "license": ",".join(license_ids), "page_size": 20}
    if category:
        params["category"] = category
    request = Request("https://api.openverse.org/v1/audio/?" + urlencode(params))
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    try:
        with urlopen(request, timeout=12) as response:
            data = json.load(response)
    except (HTTPError, URLError) as error:
        raise RuntimeError(f"Openverse unavailable ({error}). Use an offline verified manifest.") from error
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise ValueError("Unexpected Openverse audio response.")
    words = set(query.lower().split())
    ranked = []
    licenses = {("cc0", "1.0"): "CC0-1.0", ("pdm", "1.0"): "PDM-1.0", ("by", "4.0"): "CC-BY-4.0"}
    for item in data["results"]:
        if not isinstance(item, dict):
            continue
        name = item.get("license")
        license_id = licenses.get((name, item.get("license_version"))) if isinstance(name, str) else None
        duration = item.get("duration")
        tags = item.get("category") or []
        if isinstance(tags, str):
            tags = [tags]
        if (name not in license_ids or license_id is None or not https(item.get("url"))
                or (category and tags and category not in tags)
                or (seconds is not None and (type(duration) not in (int, float) or not 0 < duration <= seconds * 1000))):
            continue
        title = item.get("title") or ""
        creator = item.get("creator") or ""
        landing = item.get("foreign_landing_url")
        ranked.append(dict(id=item.get("id"), title=title, creator=creator, creatorUrl=item.get("creator_url"),
                           provider=item.get("provider"), source=item.get("source"), originalUrl=landing,
                           downloadUrl=item.get("url"), license=license_id, licenseUrl=LICENSES[license_id],
                           attribution=f"{title} — {creator}. {license_id}. {landing or ''}".strip(),
                           category=tags or ([category] if category else []), durationSeconds=duration / 1000 if type(duration) in (int, float) else None,
                           approved=False))
    return sorted(ranked, key=lambda a: (-len(words & set(a["title"].lower().split())),
                                         a["license"] == "CC-BY-4.0", a["title"]))


def cache_asset(root, asset):
    """Download a reviewed WAV with a known digest. Existing corrupt files fail loudly."""
    validate_provenance(asset)
    path = resolve_asset(root, asset["file"])
    if path.exists():
        return asset_path(root, asset)
    url = asset.get("downloadUrl")
    if not https(url):
        raise ValueError("An approved HTTPS download URL is required.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with urlopen(url, timeout=20) as response, tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp_path = Path(temp.name)
            if not https(response.geturl()):
                raise ValueError("Asset download redirected outside HTTPS.")
            limit = 32 * 1024 * 1024
            count = 0
            while chunk := response.read(65536):
                count += len(chunk)
                if count > limit:
                    raise ValueError("Asset exceeds the 32 MiB cache limit.")
                temp.write(chunk)
        if file_digest(temp_path) != asset["sha256"]:
            raise ValueError("Downloaded file checksum mismatch.")
        temp_path.replace(path)
        return path
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def inspect_audio(path):
    """Measure a local WAV without changing its gain or content."""
    try:
        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
            "format=format_name:stream=sample_rate,channels,duration", "-of", "json", str(path)
        ])
        info = json.loads(probe)
        stream, = info["streams"]
        rate, channels, duration = int(stream["sample_rate"]), int(stream["channels"]), float(stream["duration"])
        if info["format"]["format_name"] != "wav" or channels not in (1, 2) or not .035 <= duration <= 60:
            raise ValueError("Expected a mono/stereo WAV between 35 ms and 60 seconds.")
        pcm = subprocess.check_output([
            "ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0", "-ar", "24000",
            "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1"
        ])
    except (subprocess.CalledProcessError, KeyError, ValueError) as error:
        raise ValueError(f"Cannot audit {path}: {error}") from error
    samples = array("f")
    samples.frombytes(pcm)
    if not samples or not all(math.isfinite(value) for value in samples):
        raise ValueError(f"Invalid or empty audio in {path}.")
    peak = max(map(abs, samples))
    rms = math.sqrt(sum(value * value for value in samples) / len(samples))
    if peak < .002 or rms < .00013:
        raise ValueError(f"Insufficient meaningful signal in {path}.")
    clipping = sum(abs(value) >= .999 for value in samples) / len(samples)
    if clipping > .001:
        raise ValueError(f"Severe sample clipping in {path}.")
    stride = 24000 * channels
    envelope = [max(map(abs, samples[i:i + stride // 200])) for i in range(0, len(samples), stride // 200)]
    audible = [i for i, value in enumerate(envelope) if value >= max(.001, peak * .05)]
    first, last = audible[0], audible[-1]
    waveform = [max(envelope[i * len(envelope)//72:(i+1)*len(envelope)//72] or [0]) / peak
                for i in range(72)]
    fingerprint = bytes(round(127 + 125 * value / peak)
                        for value in samples[first * (stride//200):(last+1)*(stride//200)])
    return dict(durationSeconds=round(duration, 6), sampleRate=rate, channels=channels,
                peakDbfs=round(20 * math.log10(peak), 2), onsetMs=first * 5,
                waveform=[round(value, 4) for value in waveform],
                quality=dict(status="technical-pass", rmsDbfs=round(20 * math.log10(rms), 2),
                             crestDb=round(20 * math.log10(peak / rms), 2),
                             clippedFraction=round(clipping, 7), leadingMs=first*5,
                             trailingMs=max(0, round(duration*1000)-(last+1)*5),
                             signalSha256=hashlib.sha256(fingerprint).hexdigest()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    search = sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--category")
    search.add_argument("--seconds", type=float)
    search.add_argument("--license", action="append", choices=("cc0", "pdm", "by"))
    for command in ("verify", "cache", "audit"):
        sub.add_parser(command).add_argument("manifest")
    args = parser.parse_args()
    try:
        if args.command == "search":
            results = discover(args.query, category=args.category, seconds=args.seconds,
                               license_ids=args.license or ("cc0", "pdm", "by"), token=os.getenv("OPENVERSE_TOKEN"))
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            root, assets = read_library(args.manifest)
            validate = cache_asset if args.command == "cache" else asset_path
            decoded = set()
            for asset in assets:
                path = validate(root, asset)
                if args.command == "audit":
                    info = inspect_audio(path)
                    key = info["quality"]["signalSha256"]
                    if key in decoded:
                        raise ValueError(f"Duplicate decoded signal for {asset['id']}.")
                    if (abs(info["durationSeconds"] - asset["durationSeconds"]) > .01
                            or any(info[field] != asset[field] for field in ("sampleRate", "channels"))):
                        raise ValueError(f"Audio metadata mismatch for {asset['id']}.")
                    decoded.add(key)
            print(f"{len(assets)} assets verified.")
    except (ValueError, RuntimeError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

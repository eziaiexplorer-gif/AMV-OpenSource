"""Check in-tree documentation links and the distribution's font/dependency license policy."""

import json
from importlib import metadata
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^\s)]+)\)")
LICENSES = {
    "matter-js": "MIT", "playwright": "Apache-2.0",
    "playwright-core": "Apache-2.0", "three": "MIT",
    "fsevents": "MIT",
}


def check_links(files):
    issues = []
    for path in files:
        if path.suffix != ".md":
            continue
        source = (ROOT / path).read_text(encoding="utf-8")
        source = re.sub(r"(?ms)^```[^\n]*\n.*?^```\s*$", "", source)
        for match in LINK.finditer(source):
            link = urlsplit(match.group(1))
            if link.scheme or link.netloc or not link.path:
                continue
            target = (ROOT / path.parent / unquote(link.path)).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                issues.append(f"{path}: {match.group(1)}")
    return issues


def check_licenses(files):
    errors = []
    npm = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    for path, package in npm.items():
        if path and package.get("license") != LICENSES.get(path.removeprefix("node_modules/")):
            errors.append(f"Review npm license for {path}")
    numpy = metadata.metadata("numpy")
    if not set(numpy.get("License-Expression", "").split(" AND ")) == {
        "BSD-3-Clause", "0BSD", "MIT", "Zlib", "CC0-1.0"
    }:
        errors.append("Review NumPy wheel license expression")
    opencv = metadata.metadata("opencv-python")
    if opencv.get("License") != "Apache 2.0" or "LICENSE-3RD-PARTY.txt" not in opencv.get_all("License-File", []):
        errors.append("Review OpenCV wheel license notices")
    for path in files:
        if path.suffix in {".ttf", ".woff2"}:
            suffix = "-OFL.txt" if path.suffix == ".ttf" else "-LICENSE.txt"
            notice = ROOT / path.with_name(path.stem + suffix)
            if not notice.is_file() or "SIL OPEN FONT LICENSE" not in notice.read_text().upper():
                errors.append(f"Missing SIL Open Font License for {path}")
    return errors


def main():
    output = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT)
    files = [Path(name.decode()) for name in output.split(b"\0") if name]
    errors = check_links(files) + check_licenses(files)
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Checked repository-local Markdown links and license metadata across {len(files)} files.")


if __name__ == "__main__":
    main()

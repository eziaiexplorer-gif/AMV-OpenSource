#!/usr/bin/env bash
# Install locked dependencies and validate an available Chromium browser.
set -euo pipefail

skip_browser=false
if [[ $# -gt 1 ]] || [[ $# -eq 1 && "$1" != "--skip-browser" ]]; then
  printf 'Usage: bash scripts/setup.sh [--skip-browser]\n' >&2
  exit 2
fi
if [[ $# -eq 1 ]]; then
  skip_browser=true
fi

repo_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$repo_dir"

for tool in python3 node npm ffmpeg ffprobe; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    printf 'Missing prerequisite: %s. See docs/INSTALLATION.md.\n' "$tool" >&2
    exit 1
  fi
done

python3 -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else "Use Python 3.12 for the tested lock.")'
node -e 'if (parseInt(process.versions.node) < 20) { console.error("Use Node 20 or newer."); process.exit(1); }'

export PIP_CACHE_DIR="$repo_dir/.cache/pip"
export npm_config_cache="$repo_dir/.cache/npm"
export PLAYWRIGHT_BROWSERS_PATH="$repo_dir/.cache/ms-playwright"
mkdir -p -- "$PIP_CACHE_DIR" "$npm_config_cache" "$PLAYWRIGHT_BROWSERS_PATH"

python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.lock.txt
.venv/bin/python -m pip check
npm ci --no-audit --no-fund

if [[ "$skip_browser" == false ]]; then
  if ! node scripts/render_runtime.js; then
    npx --no-install playwright install chromium
    node scripts/render_runtime.js
  fi
else
  printf 'Browser validation/download skipped; run node scripts/render_runtime.js before rendering.\n'
fi

printf 'Dependencies installed. Activation and validation: docs/INSTALLATION.md\n'

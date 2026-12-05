param([switch]$SkipBrowser)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
foreach ($tool in @('py', 'node', 'npm.cmd', 'ffmpeg', 'ffprobe')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Prasyarat belum tersedia: $tool. Baca docs/INSTALLATION.md, lalu buka ulang terminal setelah mengubah PATH."
    }
}
function Confirm-Exit([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed with exit code $LASTEXITCODE." }
}
py -3.12 -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32 else 1)"
Confirm-Exit 'Python 3.12 64-bit'
node -e "if (parseInt(process.versions.node) < 20) process.exit(1)"
Confirm-Exit 'Node version check (20+)'
ffmpeg -version | Select-Object -First 1
Confirm-Exit 'FFmpeg'
ffprobe -version | Select-Object -First 1
Confirm-Exit 'FFprobe'
py -3.12 -m venv .venv
Confirm-Exit 'Python 3.12 venv'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.cache/ms-playwright'
$env:PIP_CACHE_DIR = Join-Path $PWD '.cache/pip'
$env:npm_config_cache = Join-Path $PWD '.cache/npm'
& .\.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.lock.txt
Confirm-Exit 'Python dependency install'
& .\.venv\Scripts\python.exe -m pip check
Confirm-Exit 'Python dependency check'
npm.cmd ci --no-audit --no-fund
Confirm-Exit 'Node dependency install'
if (-not $SkipBrowser) {
    node scripts/render_runtime.js
    if ($LASTEXITCODE -ne 0) {
        npx.cmd --no-install playwright install chromium
        Confirm-Exit 'Local Chromium installation'
        node scripts/render_runtime.js
        Confirm-Exit 'Chromium smoke check'
    }
    node scripts/render_runtime.js --webgl
    Confirm-Exit 'WebGL2 render check'
}
Write-Output 'Setup complete. Invoke .\.venv\Scripts\python.exe from the repository root.'

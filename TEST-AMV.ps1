param([switch]$RenderSamples)
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Jalankan INSTALL-AMV.cmd terlebih dahulu.' }
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PSScriptRoot '.cache/ms-playwright'
$options = @()
if ($RenderSamples) { $options += '--render-samples' }
& $python (Join-Path $PSScriptRoot 'scripts/check_installation.py') @options
exit $LASTEXITCODE

$ErrorActionPreference = 'Stop'
$logDirectory = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
$log = Join-Path $logDirectory ('install-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $log | Out-Null
try {
    Write-Host "Memasang AMV di $PSScriptRoot"
    & (Join-Path $PSScriptRoot 'scripts/setup.ps1')
    Write-Host 'Instalasi selesai. Jalankan TEST-AMV.cmd lalu OPEN-GALLERY.cmd.'
} finally {
    Stop-Transcript | Out-Null
    Write-Host "Log instalasi: $log"
}

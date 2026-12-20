[CmdletBinding()]
param(
    [int]$MaxItems = 120,
    [string]$BackupDir = 'G:\My Drive\ai-daily-summary'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Get-Command python -ErrorAction Stop
$driveRoot = Split-Path -Parent $BackupDir
if ($BackupDir -and (Test-Path -LiteralPath $driveRoot -PathType Container)) {
    & $python.Source "$root\src\run_daily.py" --max-items $MaxItems --draft-minutes 270 --total-minutes 300 --backup-dir $BackupDir --push
} else {
    Write-Host "Google Drive mirror skipped: mounted path unavailable ($driveRoot)"
    & $python.Source "$root\src\run_daily.py" --max-items $MaxItems --draft-minutes 270 --total-minutes 300 --push
}
exit $LASTEXITCODE

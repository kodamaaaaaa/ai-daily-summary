[CmdletBinding()]
param(
    [int]$MaxItems = 30,
    [string]$BackupDir = $env:GOOGLE_DRIVE_BACKUP_DIR
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Get-Command python -ErrorAction Stop
if ($BackupDir) {
    & $python.Source "$root\src\run_daily.py" --max-items $MaxItems --backup-dir $BackupDir --push
} else {
    & $python.Source "$root\src\run_daily.py" --max-items $MaxItems --push
}
exit $LASTEXITCODE

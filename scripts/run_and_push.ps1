[CmdletBinding()]
param(
    [int]$MaxItems = 30
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Get-Command python -ErrorAction Stop
& $python.Source "$root\src\run_daily.py" --max-items $MaxItems --push
exit $LASTEXITCODE

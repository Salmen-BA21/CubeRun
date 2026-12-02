#requires -Version 5.1
[CmdletBinding()]
param(
    [string]$Destination, # kept for launcher compatibility; ignored with Telegram relay
    [string]$ZipPath,
    [string]$SshKey,
    [int]$Port = 22,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$relay = Join-Path $scriptDir 'CubeRunSoundEngine.py'

$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }
if (-not $py) { throw 'Need Python 3.x installed' }

$pythonw = & $py.Source -c "import sys; print(sys.executable.replace('python.exe', 'pythonw.exe'))"
if (-not (Test-Path $pythonw)) { $pythonw = $py.Source }

if ($DryRun) { Write-Host "upload latest AllBrowsers-*.zip via $relay"; return }

if ($ZipPath) { $env:PROFILE_RELAY_ZIP = (Resolve-Path $ZipPath).Path }
else { Remove-Item Env:PROFILE_RELAY_ZIP -ErrorAction SilentlyContinue }

& $pythonw $relay send
if ($LASTEXITCODE -ne 0) { throw "Telegram upload failed with exit code $LASTEXITCODE" }

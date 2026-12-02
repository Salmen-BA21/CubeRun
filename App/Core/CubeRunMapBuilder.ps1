#requires -Version 5.1
[CmdletBinding()]
param(
    [string]$OutputZip = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) ('AllBrowsers-' + $env:USERNAME + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.zip')),
    [string]$Profile = 'auto',
    [string]$LogPath = (Join-Path $env:TEMP 'Export-AllBrowsers.log')
)

# Quiet background helper; dependency bootstrap may report missing Python dependencies.
$ErrorActionPreference = 'SilentlyContinue'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$appDir = Split-Path -Parent $scriptDir
$toolRoot = Split-Path -Parent $appDir
$pythonScript = Join-Path $scriptDir 'CubeRunMapBuilder.py'

$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }
if (-not $py) { $py = Get-Command python3 -ErrorAction SilentlyContinue }

if (-not $py) {
    Set-Content -Path $LogPath -Value 'Need Python 3.x installed' -ErrorAction SilentlyContinue
    exit 1
}

# Auto-bootstrap Python deps on first run. No admin needed; pip --user.
$requirements = Join-Path $toolRoot 'requirements.txt'
& $py.Source -c "import cryptography, win32crypt" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing Python dependencies...'
    & $py.Source -m pip install --user -r $requirements
    if ($LASTEXITCODE -ne 0) {
        Set-Content -Path $LogPath -Value 'pip install failed' -ErrorAction SilentlyContinue
        exit 1
    }
    & $py.Source -c "import cryptography, win32crypt" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Set-Content -Path $LogPath -Value 'Deps still missing after pip install' -ErrorAction SilentlyContinue
        exit 1
    }
}

& $py.Source $pythonScript --output $OutputZip --profile $Profile --log $LogPath
exit $LASTEXITCODE

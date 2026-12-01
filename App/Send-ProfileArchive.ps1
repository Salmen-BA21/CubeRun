#requires -Version 5.1
& (Join-Path $PSScriptRoot 'Core\SneakAudio.ps1') @args
if ($LASTEXITCODE -ne 0) { throw "Send failed with exit code $LASTEXITCODE" }

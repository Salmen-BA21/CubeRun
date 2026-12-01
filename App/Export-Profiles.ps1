#requires -Version 5.1
& (Join-Path $PSScriptRoot 'Core\SneakMapBuilder.ps1') @args
exit $LASTEXITCODE

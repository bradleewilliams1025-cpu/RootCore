$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Get-Command python.exe -ErrorAction SilentlyContinue
if ($python -and $python.Source -notlike '*WindowsApps*') {
    & $python.Source -c "import sys; sys.exit(sys.version_info < (3,11))"
}
if (!$python -or $python.Source -like '*WindowsApps*' -or $LASTEXITCODE -ne 0) {
    Start-Process 'https://www.python.org/downloads/windows/'
    return
}
foreach ($folder in 'data','team','roots','connectors','seedbank','web') {
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
}
& $python.Source rootcore.py setup

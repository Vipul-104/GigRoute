param([switch]$Classic, [switch]$Rebuild)
if (!$Classic) {
    & (Join-Path $PSScriptRoot 'run-web.ps1') -Rebuild:$Rebuild
    return
}
# Launch from any working directory. Keep the demo private to this machine.
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    throw 'Follow the Python 3.11 setup in README.md before launching.'
}
Push-Location $PSScriptRoot
try {
    & $python -m gigroute.database
    if ($LASTEXITCODE -ne 0) { throw 'Database check failed.' }
    & $python -m streamlit run app.py --server.address=127.0.0.1 --server.port=8536 --server.headless=true --browser.gatherUsageStats=false
    if ($LASTEXITCODE -ne 0) { throw 'Streamlit did not exit normally.' }
} finally {
    Pop-Location
}

# Serve the Next.js export and FastAPI together on loopback.
param([switch]$Rebuild)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (!(Test-Path $python)) { throw 'Set up the Python environment in README.md first.' }
    if ($Rebuild -or !(Test-Path 'frontend\out\index.html')) {
        if (!(Test-Path 'frontend\node_modules\.bin\next.cmd')) {
            npm.cmd --prefix frontend ci
            if ($LASTEXITCODE -ne 0) { throw 'Frontend install failed.' }
        }
        npm.cmd --prefix frontend run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    }
    & $python -m gigroute.serve
} finally {
    Pop-Location
}

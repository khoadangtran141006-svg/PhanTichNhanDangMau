$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\backend"

py -3.11 --version *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.11 is required. Install Python 3.11, then verify it with: py -0p"
}

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create backend\.venv with Python 3.11." }
}

& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }

& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --port 8000

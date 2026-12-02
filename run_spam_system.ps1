Set-Location -Path $PSScriptRoot

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   KHOI DONG HE THONG PHAN LOAI EMAIL SPAM / HAM (SPAMGUARD ML)       " -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

function Test-TcpPort {
    param([string]$HostName = "127.0.0.1", [int]$Port, [int]$TimeoutMs = 500)
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect($HostName, $Port, $null, $null)
        $connected = $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)
        if ($connected -and $client.Connected) {
            $client.EndConnect($iar)
            $client.Close()
            return $true
        }
        $client.Close()
        return $false
    } catch {
        return $false
    }
}

# 1. Tim Python (uu tien moi truong da cai san flask)
$pythonCandidates = @()
foreach ($candidate in @(
    (Join-Path $PSScriptRoot "venv\Scripts\python.exe"),
    (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
    "$env:LOCALAPPDATA\Python\bin\python.exe"
)) {
    if (Test-Path -LiteralPath $candidate) {
        $pythonCandidates += $candidate
    }
}
$cmdPy = Get-Command python -ErrorAction SilentlyContinue
if ($cmdPy) { $pythonCandidates += $cmdPy.Source }

$pythonExe = $null
$hasFlask = $false
foreach ($py in ($pythonCandidates | Select-Object -Unique)) {
    & $py -c "import flask" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $pythonExe = "`"$py`""
        $hasFlask = $true
        break
    }
}
if (-not $pythonExe) {
    if ($pythonCandidates.Count -gt 0) {
        $pythonExe = "`"$($pythonCandidates[0])`""
    } else {
        $pythonExe = "python"
    }
}

# 2. Tim .NET 10 SDK
$dotnetExe = $null
if (Get-Command dotnet -ErrorAction SilentlyContinue) {
    $dotnetExe = "dotnet"
} else {
    foreach ($candidate in @(
        "C:\Program Files\dotnet\dotnet.exe",
        "$env:USERPROFILE\.dotnet\dotnet.exe",
        "$env:LOCALAPPDATA\Microsoft\dotnet\dotnet.exe"
    )) {
        if (Test-Path -LiteralPath $candidate) {
            $dotnetExe = "`"$candidate`""
            break
        }
    }
}

# 3. Khoi chay Python Flask AI Service (Port 5000) — tu dong pip install neu thieu flask
Write-Host "[1/3] Khoi chay Python Flask AI Service (Port 5000)..." -ForegroundColor Yellow
$pipInstallStep = if (-not $hasFlask) { "echo Dang cai dat thu vien Python (requirements.txt)... && $pythonExe -m pip install -r requirements.txt && " } else { "" }
Start-Process cmd -WorkingDirectory $PSScriptRoot -ArgumentList "/k ${pipInstallStep}set SPAMGUARD_API_URL=http://127.0.0.1:5049 && set FLASK_DEBUG=0 && $pythonExe app\app.py"

Start-Sleep -Seconds 2

# 4. Khoi chay .NET 10 Backend API (Port 5049)
if ($dotnetExe) {
    Write-Host "[2/3] Khoi chay .NET 10 SpamGuard.Api (Port 5049)..." -ForegroundColor Yellow
    Start-Process cmd -WorkingDirectory $PSScriptRoot -ArgumentList "/k $dotnetExe run --project Backend\src\SpamGuard.Api --launch-profile http"
    for ($i = 0; $i -lt 35; $i++) {
        if (Test-TcpPort -HostName "127.0.0.1" -Port 5049) { break }
        Start-Sleep -Seconds 1
    }
} else {
    Write-Host "[2/3] Chua tim thay .NET 10 SDK — van chay day du Web (5173) + Python Swagger (5000)." -ForegroundColor Cyan
}

# 5. Khoi chay React 19 Vite Frontend (Port 5173)
Write-Host "[3/3] Khoi chay React 19 Vite Frontend (Port 5173)..." -ForegroundColor Yellow
$frontendDir = Join-Path $PSScriptRoot "frontend"
$nodeDir = $null
foreach ($dir in @("C:\Program Files\nodejs", "$env:LOCALAPPDATA\Programs\nodejs")) {
    if (Test-Path -LiteralPath (Join-Path $dir "npm.cmd")) {
        $nodeDir = $dir
        break
    }
}
$pathPrefix = if ($nodeDir) { "set `"PATH=$nodeDir;%PATH%`" && " } else { "" }
$installStep = if (-not (Test-Path -LiteralPath (Join-Path $frontendDir "node_modules"))) { "npm install && " } else { "" }
Start-Process cmd -WorkingDirectory $frontendDir -ArgumentList "/k ${pathPrefix}${installStep}set BACKEND_PROXY_TARGET=http://127.0.0.1:5049 && set PYTHON_PROXY_TARGET=http://127.0.0.1:5000 && npm run dev"

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Green
Write-Host " He thong SpamGuard ML dang chay:" -ForegroundColor Green
Write-Host " - Giao dien Web:          http://localhost:5173" -ForegroundColor White
Write-Host " - Backend Swagger (.NET): http://127.0.0.1:5049/swagger" -ForegroundColor White
Write-Host " - Python AI Swagger:      http://127.0.0.1:5000/swagger" -ForegroundColor White
Write-Host "======================================================================" -ForegroundColor Green

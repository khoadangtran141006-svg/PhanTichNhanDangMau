Set-Location -Path $PSScriptRoot

if (Test-Path (Join-Path $PSScriptRoot "clean_backend.ps1")) {
    & (Join-Path $PSScriptRoot "clean_backend.ps1")
}

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   HE THONG PHAT HIEN SU DUNG DIEN THOAI KHI HOC ONLINE (NDDT ML)      " -ForegroundColor Cyan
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

# 1. Tim duong dan Python
$pythonExe = $null
foreach ($candidate in @(
    (Join-Path $PSScriptRoot "venv\Scripts\python.exe"),
    (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
    "$env:LOCALAPPDATA\Python\bin\python.exe"
)) {
    if (Test-Path $candidate) {
        $pythonExe = "`"$candidate`""
        break
    }
}
if (-not $pythonExe) {
    $pythonExe = "python"
}

# 2. Tim duong dan .NET 10 SDK
$dotnetExe = $null
if (Get-Command dotnet -ErrorAction SilentlyContinue) {
    $dotnetExe = "dotnet"
} else {
    foreach ($candidate in @(
        "C:\Program Files\dotnet\dotnet.exe",
        "$env:USERPROFILE\.dotnet\dotnet.exe",
        "$env:LOCALAPPDATA\Microsoft\dotnet\dotnet.exe"
    )) {
        if (Test-Path $candidate) {
            $dotnetExe = "`"$candidate`""
            break
        }
    }
}

Write-Host "[1/3] Khoi chay Python Flask AI Service (Port 5000)..." -ForegroundColor Yellow
Start-Process cmd -ArgumentList "/k cd /d `"$PSScriptRoot`" && set ONLINEPROCTOR_API_URL=http://127.0.0.1:5049 && $pythonExe app\app.py"

Start-Sleep -Seconds 2

if ($dotnetExe) {
    Write-Host "[2/3] Khoi chay .NET 10 Backend API & Swagger Kep (Port 5049)..." -ForegroundColor Yellow
    Start-Process cmd -ArgumentList "/k cd /d `"$PSScriptRoot`" && $dotnetExe run --project Backend\src\OnlineProctor.Api --launch-profile http"

    Write-Host "      Dang cho .NET Backend khoi dong tai 127.0.0.1:5049 (toi da 35 giay)..." -ForegroundColor DarkGray
    $backendReady = $false
    for ($i = 0; $i -lt 35; $i++) {
        if (Test-TcpPort -HostName "127.0.0.1" -Port 5049) {
            $backendReady = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    if ($backendReady) {
        Write-Host "      -> .NET Backend da san sang tai http://127.0.0.1:5049!" -ForegroundColor Green
    } else {
        Write-Host "      [CANH BAO] Chua thay cong 5049 phan hoi sau 35 giay. Xem cua so CMD cua .NET Backend!" -ForegroundColor Yellow
    }
} else {
    Write-Host "[2/3] Chua tim thay .NET 10 SDK (dotnet.exe)." -ForegroundColor Yellow
    Write-Host "      -> He thong van hoat dong day du qua Web (5173) + Python AI Swagger (http://127.0.0.1:5000/swagger)!" -ForegroundColor Cyan
}

Write-Host "[3/3] Khoi chay React 19 Vite Frontend (Port 5173)..." -ForegroundColor Yellow
$nodeDir = "$env:LOCALAPPDATA\Programs\nodejs"
$pathPrefix = if (Test-Path $nodeDir) { "set `"PATH=$nodeDir;%PATH%`" && " } else { "" }
$installStep = if (-not (Test-Path (Join-Path $PSScriptRoot "frontend\node_modules"))) { "npm install && " } else { "" }
Start-Process cmd -ArgumentList "/k cd /d `"$PSScriptRoot\frontend`" && ${pathPrefix}${installStep}set BACKEND_PROXY_TARGET=http://127.0.0.1:5049 && set PYTHON_PROXY_TARGET=http://127.0.0.1:5000 && npm run dev"

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Green
Write-Host " He thong OnlineProctor Phone Detection ML dang chay:" -ForegroundColor Green
Write-Host " - Giao dien Web (Upload/Webcam): http://localhost:5173" -ForegroundColor White
Write-Host " - Backend Swagger Kep (.NET):    http://127.0.0.1:5049/swagger" -ForegroundColor White
Write-Host " - Python AI Swagger Doc lap:     http://127.0.0.1:5000/swagger" -ForegroundColor White
Write-Host "======================================================================" -ForegroundColor Green

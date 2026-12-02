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

function Wait-ForPort {
    param([int]$Port, [int]$MaxSeconds = 25, [string]$Label = "Service")
    for ($i = 0; $i -lt $MaxSeconds; $i++) {
        if ((Test-TcpPort -HostName "127.0.0.1" -Port $Port) -or (Test-TcpPort -HostName "::1" -Port $Port)) {
            Write-Host "      -> $Label da san sang tai cong $Port!" -ForegroundColor Green
            return $true
        }
        Start-Sleep -Seconds 1
    }
    Write-Host "      [CANH BAO] Chua thay $Label phan hoi o cong $Port sau ${MaxSeconds}s. Xem cua so PowerShell cua dich vu nay!" -ForegroundColor Yellow
    return $false
}

# 1. Tim duong dan Python
$pythonExe = $null
foreach ($candidate in @(
    (Join-Path $PSScriptRoot "venv\Scripts\python.exe"),
    (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
    "$env:LOCALAPPDATA\Python\bin\python.exe"
)) {
    if (Test-Path -LiteralPath $candidate) {
        $pythonExe = $candidate
        break
    }
}
if (-not $pythonExe) {
    $cmdPy = Get-Command python -ErrorAction SilentlyContinue
    if ($cmdPy) { $pythonExe = $cmdPy.Source } else { $pythonExe = "python" }
}

# 2. Tim duong dan .NET 10 SDK
$dotnetExe = $null
$cmdDotnet = Get-Command dotnet -ErrorAction SilentlyContinue
if ($cmdDotnet) {
    $dotnetExe = $cmdDotnet.Source
} else {
    foreach ($candidate in @(
        "C:\Program Files\dotnet\dotnet.exe",
        "$env:USERPROFILE\.dotnet\dotnet.exe",
        "$env:LOCALAPPDATA\Microsoft\dotnet\dotnet.exe"
    )) {
        if (Test-Path -LiteralPath $candidate) {
            $dotnetExe = $candidate
            break
        }
    }
}

# 3. Tim duong dan Node.js / npm
$nodeBinDir = $null
$cmdNpm = Get-Command npm -ErrorAction SilentlyContinue
if ($cmdNpm) {
    $nodeBinDir = Split-Path -Parent $cmdNpm.Source
} else {
    foreach ($dir in @(
        "C:\Program Files\nodejs",
        "$env:LOCALAPPDATA\Programs\nodejs"
    )) {
        if (Test-Path -LiteralPath (Join-Path $dir "npm.cmd")) {
            $nodeBinDir = $dir
            break
        }
    }
}

# === [1/3] Khoi chay Python Flask AI Service (Port 5000) ===
# Dung Start-Process powershell voi -WorkingDirectory de ho tro 100% duong dan co dau tieng Viet va khoang trang
Write-Host "[1/3] Khoi chay Python Flask AI Service (Port 5000)..." -ForegroundColor Yellow
$pyCmd = "`$env:SPAMGUARD_API_URL='http://127.0.0.1:5049'; `$env:FLASK_DEBUG='0'; & '$pythonExe' 'app\app.py'"
Start-Process -FilePath "powershell.exe" -WorkingDirectory $PSScriptRoot -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $pyCmd)
$pyReady = Wait-ForPort -Port 5000 -MaxSeconds 20 -Label "Python AI Service"

# === [2/3] Khoi chay .NET 10 SpamGuard.Api & Swagger Kep (Port 5049) ===
if ($dotnetExe) {
    Write-Host "[2/3] Khoi chay .NET 10 SpamGuard.Api & Swagger Kep (Port 5049)..." -ForegroundColor Yellow
    $dnCmd = "& '$dotnetExe' run --project 'Backend\src\SpamGuard.Api' --launch-profile http"
    Start-Process -FilePath "powershell.exe" -WorkingDirectory $PSScriptRoot -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $dnCmd)
    $dnReady = Wait-ForPort -Port 5049 -MaxSeconds 35 -Label ".NET 10 Backend API"
} else {
    Write-Host "[2/3] Chua tim thay .NET 10 SDK (dotnet.exe) — van chay day du Web (5173) + Python Swagger (5000)." -ForegroundColor Cyan
}

# === [3/3] Khoi chay React 19 Vite Frontend (Port 5173) ===
$frontendDir = Join-Path $PSScriptRoot "frontend"
if ($nodeBinDir) {
    Write-Host "[3/3] Khoi chay React 19 Vite Frontend (Port 5173)..." -ForegroundColor Yellow
    $needInstall = -not (Test-Path -LiteralPath (Join-Path $frontendDir "node_modules"))
    $installCmd = if ($needInstall) { "Write-Host 'Dang cai dat node_modules (lan dau)...' -ForegroundColor Cyan; npm install; if (`$LASTEXITCODE -ne 0) { Write-Host 'npm install that bai!' -ForegroundColor Red; return }; " } else { "" }
    $feCmd = "`$env:PATH='$nodeBinDir;' + `$env:PATH; `$env:BACKEND_PROXY_TARGET='http://127.0.0.1:5049'; `$env:PYTHON_PROXY_TARGET='http://127.0.0.1:5000'; ${installCmd}npm run dev"
    Start-Process -FilePath "powershell.exe" -WorkingDirectory $frontendDir -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $feCmd)
    $feReady = Wait-ForPort -Port 5173 -MaxSeconds 30 -Label "React Vite Frontend"
} else {
    Write-Host "[3/3] KHONG TIM THAY Node.js / npm! Hay cai Node.js LTS (https://nodejs.org) de chay Frontend cong 5173." -ForegroundColor Red
}

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Green
Write-Host " He thong SpamGuard ML da khoi dong:" -ForegroundColor Green
Write-Host " - Giao dien Web (React):  http://localhost:5173" -ForegroundColor White
Write-Host " - Swagger Kep (.NET+AI):  http://127.0.0.1:5049/swagger" -ForegroundColor White
Write-Host " - Python AI Swagger:      http://127.0.0.1:5000/swagger" -ForegroundColor White
Write-Host "======================================================================" -ForegroundColor Green

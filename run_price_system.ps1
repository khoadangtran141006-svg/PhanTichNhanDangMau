Set-Location -Path $PSScriptRoot

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   KHOI DONG HE THONG DU DOAN GIA DIEN THOAI (MOBILEPRICE ML)         " -ForegroundColor Cyan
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

$pythonExe = $null
foreach ($candidate in @(
    (Join-Path $PSScriptRoot "venv\Scripts\python.exe"),
    (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
    "C:\Users\admin\AppData\Local\Python\bin\python.exe"
)) {
    if (Test-Path $candidate) {
        $pythonExe = "`"$candidate`""
        break
    }
}
if (-not $pythonExe) {
    $pythonExe = "python"
}

Write-Host "[1/3] Khoi chay Python AI Service (Port 5000)..." -ForegroundColor Yellow
Start-Process cmd -ArgumentList "/k cd /d `"$PSScriptRoot`" && set MOBILEPRICE_API_URL=http://127.0.0.1:5049 && $pythonExe app\app.py"

Start-Sleep -Seconds 2

if (Get-Command dotnet -ErrorAction SilentlyContinue) {
    Write-Host "[2/3] Khoi chay .NET 10 Backend API (Port 5049)..." -ForegroundColor Yellow
    Start-Process cmd -ArgumentList "/k cd /d `"$PSScriptRoot`" && dotnet run --project Backend\src\MobilePrice.Api --launch-profile http"

    Write-Host "      Dang cho .NET Backend khoi dong tai 127.0.0.1:5049 (toi da 25 giay)..." -ForegroundColor DarkGray
    for ($i = 0; $i -lt 25; $i++) {
        if (Test-TcpPort -HostName "127.0.0.1" -Port 5049) {
            Write-Host "      -> .NET Backend da san sang tai http://127.0.0.1:5049!" -ForegroundColor Green
            break
        }
        Start-Sleep -Seconds 1
    }
} else {
    Write-Host "[2/3] Chua tim thay 'dotnet' trong PATH -> Tam bo qua .NET 10 API (ban van dung duoc Swagger Python tai http://127.0.0.1:5000/swagger)." -ForegroundColor Yellow
}

Write-Host "[3/3] Khoi chay React Frontend (Port 5173)..." -ForegroundColor Yellow
$nodeDir = "C:\Users\admin\AppData\Local\Programs\nodejs"
$pathPrefix = if (Test-Path $nodeDir) { "set `"PATH=$nodeDir;%PATH%`" && " } else { "" }
Start-Process cmd -ArgumentList "/k cd /d `"$PSScriptRoot\frontend`" && ${pathPrefix}set BACKEND_PROXY_TARGET=http://127.0.0.1:5049 && set PYTHON_PROXY_TARGET=http://127.0.0.1:5000 && npm run dev"

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Green
Write-Host " He thong MobilePrice ML dang chay:" -ForegroundColor Green
Write-Host " - Giao dien Web:          http://localhost:5173" -ForegroundColor White
Write-Host " - Backend Swagger (.NET): http://127.0.0.1:5049/swagger" -ForegroundColor White
Write-Host " - Python AI Swagger:      http://127.0.0.1:5000/swagger" -ForegroundColor White
Write-Host "======================================================================" -ForegroundColor Green

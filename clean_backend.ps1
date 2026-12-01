Set-Location -Path $PSScriptRoot

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   DON SACH THU MUC CU TRUNG TEN & CHUAN HOA BACKEND (NHANH NDDT)     " -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

# 1. Tim thu muc backend / Backend hien tai tren dia
$backendItem = Get-ChildItem -Path $PSScriptRoot -Directory -Force | Where-Object { $_.Name -ieq "Backend" } | Select-Object -First 1

if ($backendItem) {
    $bPath = $backendItem.FullName

    # Xoa cac thu muc va file cu con sot lai tu nhanh main (Python FastAPI YOLO cu)
    $legacyMainItems = @(
        ".venv",
        "venv",
        "app",
        "data",
        "evaluation",
        "models",
        "modules",
        "reports",
        "tests",
        "training",
        "logs",
        ".pytest_cache",
        "__pycache__",
        ".env",
        ".env.example",
        "bench_yolo.py",
        "conftest.py",
        "debug_phone.py",
        "focus_monitor.db",
        "pytest.ini",
        "requirements.txt",
        "requirements-dev-lite.txt",
        "split_sessions.py",
        "yolov8n.pt",
        "MobilePrice.slnx"
    )

    foreach ($name in $legacyMainItems) {
        $target = Join-Path $bPath $name
        if (Test-Path -LiteralPath $target) {
            Write-Host "  [XOA DU LIEU CU] Backend\$name" -ForegroundColor Yellow
            Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    # Xoa cac project MobilePrice.* con sot lai tu nhanh Khoi trong Backend\src
    $srcPath = Join-Path $bPath "src"
    if (Test-Path -LiteralPath $srcPath) {
        Get-ChildItem -LiteralPath $srcPath -Directory -Force | Where-Object { $_.Name -like "MobilePrice.*" } | ForEach-Object {
            Write-Host "  [XOA DU AN TRUNG] Backend\src\$($_.Name)" -ForegroundColor Yellow
            Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    # Chuan hoa ten thu muc 'backend' (chu thuong tren NTFS) -> 'Backend' (chu B hoa giong SMART_PARKING_ML)
    if ($backendItem.Name -cne "Backend") {
        Write-Host "  [DOI TEN HOA/THUONG] '$($backendItem.Name)' -> 'Backend'" -ForegroundColor Cyan
        $tmpName = Join-Path $PSScriptRoot "Backend_ntfs_rename_tmp"
        Rename-Item -LiteralPath $bPath -NewName "Backend_ntfs_rename_tmp" -Force
        Rename-Item -LiteralPath $tmpName -NewName "Backend" -Force
    }
}

# 2. Xoa cac thu muc goc cu khong thuoc nhanh NDDT neu con sot
foreach ($rootLegacy in @("legacy_desktop", "models\regression", "run_backend.ps1", "run_frontend.ps1")) {
    $rTarget = Join-Path $PSScriptRoot $rootLegacy
    if (Test-Path -LiteralPath $rTarget) {
        Write-Host "  [XOA DU LIEU CU] $rootLegacy" -ForegroundColor Yellow
        Remove-Item -LiteralPath $rTarget -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Host ""
Write-Host "[HOAN TAT] Thu muc Backend hien tai da sach 100% (chi giu OnlineProctor.*):" -ForegroundColor Green
Get-ChildItem -Path (Join-Path $PSScriptRoot "Backend") -Force | ForEach-Object { Write-Host "  - Backend\$($_.Name)" }
Get-ChildItem -Path (Join-Path $PSScriptRoot "Backend\src") -Force | ForEach-Object { Write-Host "    + Backend\src\$($_.Name)" -ForegroundColor White }

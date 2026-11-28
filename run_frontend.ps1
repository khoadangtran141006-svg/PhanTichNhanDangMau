# Chạy frontend (PowerShell). Dùng:  .\run_frontend.ps1  rồi mở http://localhost:5500
Set-Location "$PSScriptRoot\frontend"
python -m http.server 5500

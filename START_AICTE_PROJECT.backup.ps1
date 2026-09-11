$ErrorActionPreference = "Stop"

$PROJECT_DIR = "D:\Pavan clg notes\Sem 7\Project\PRJ_156_Server_Log_System"
$CLOUDFLARED = "$env:USERPROFILE\cloudflared\cloudflared.exe"

Set-Location $PROJECT_DIR

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "       AICTE PROJECT STARTUP" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# ------------------------------------------------------------
# 1. Check Docker
# ------------------------------------------------------------

Write-Host "[1/5] Checking Docker..." -ForegroundColor Yellow

docker info *> $null

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker Desktop is not running." -ForegroundColor Red
    Write-Host "Start Docker Desktop and run this script again." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Docker is running." -ForegroundColor Green

# ------------------------------------------------------------
# 2. Start backend services
# ------------------------------------------------------------

Write-Host ""
Write-Host "[2/5] Starting backend services..." -ForegroundColor Yellow

docker compose up -d

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker Compose failed." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Docker services started." -ForegroundColor Green

# ------------------------------------------------------------
# 3. Start frontend
# ------------------------------------------------------------

Write-Host ""
Write-Host "[3/5] Starting frontend server..." -ForegroundColor Yellow

$frontend = Get-Process python -ErrorAction SilentlyContinue |
    Where-Object {
        $_.Path -and
        $_.Path -like "*python*"
    }

if (-not $frontend) {
    Start-Process powershell.exe `
        -ArgumentList "-NoExit", "-Command", "Set-Location '$PROJECT_DIR'; python -m http.server 5500 --directory frontend" `
        -WindowStyle Normal
}

Start-Sleep -Seconds 2

try {
    Invoke-WebRequest "http://localhost:5500" -UseBasicParsing -TimeoutSec 5 | Out-Null
    Write-Host "Frontend is running on port 5500." -ForegroundColor Green
}
catch {
    Write-Host "ERROR: Frontend server did not start." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

# ------------------------------------------------------------
# 4. Start Cloudflare tunnels
# ------------------------------------------------------------

Write-Host ""
Write-Host "[4/5] Starting Cloudflare tunnels..." -ForegroundColor Yellow

if (-not (Test-Path $CLOUDFLARED)) {
    Write-Host "ERROR: cloudflared.exe not found:" -ForegroundColor Red
    Write-Host $CLOUDFLARED -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Start-Process powershell.exe `
    -ArgumentList "-NoExit", "-Command", "& '$CLOUDFLARED' tunnel --url http://localhost:5500" `
    -WindowStyle Normal

Start-Sleep -Seconds 5

Start-Process powershell.exe `
    -ArgumentList "-NoExit", "-Command", "& '$CLOUDFLARED' tunnel --url http://localhost:8002" `
    -WindowStyle Normal

Start-Sleep -Seconds 8

# ------------------------------------------------------------
# 5. Final health check
# ------------------------------------------------------------

Write-Host ""
Write-Host "[5/5] Checking backend health..." -ForegroundColor Yellow

docker compose ps

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "       AICTE PROJECT STARTED" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Frontend:" -ForegroundColor Cyan
Write-Host "http://localhost:5500" -ForegroundColor White
Write-Host ""
Write-Host "Action API:" -ForegroundColor Cyan
Write-Host "http://localhost:8002" -ForegroundColor White
Write-Host ""
Write-Host "Cloudflare tunnels have been started." -ForegroundColor Green
Write-Host ""
Write-Host "Check the two Cloudflare terminal windows for the public URLs." -ForegroundColor Yellow
Write-Host ""
Write-Host "Keep Docker Desktop, frontend and both Cloudflare windows running." -ForegroundColor Yellow
Write-Host ""
Read-Host "Press Enter to close this startup window"
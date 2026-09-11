$ErrorActionPreference = "Stop"

$PROJECT_DIR = "D:\Pavan clg notes\Sem 7\Project\PRJ_156_Server_Log_System"
$CLOUDFLARED = "$env:USERPROFILE\cloudflared\cloudflared.exe"

$API_CONFIG = "$PROJECT_DIR\frontend\js\api.js"
$ACTION_API = "$PROJECT_DIR\action_api\main.py"

Set-Location $PROJECT_DIR

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "       AICTE PROJECT STARTUP" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# ------------------------------------------------------------
# 1. Check Docker
# ------------------------------------------------------------

Write-Host "[1/8] Checking Docker..." -ForegroundColor Yellow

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
Write-Host "[2/8] Starting backend services..." -ForegroundColor Yellow

docker compose up -d

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker Compose failed." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Docker services started." -ForegroundColor Green

Write-Host ""
Write-Host "Waiting for OpenSearch health..." -ForegroundColor Yellow

$healthy = $false

for ($i = 1; $i -le 30; $i++) {

    $status = docker inspect opensearch --format "{{.State.Health.Status}}" 2>$null

    if ($status -eq "healthy") {
        $healthy = $true
        break
    }

    Start-Sleep -Seconds 2
}

if (-not $healthy) {
    Write-Host "ERROR: OpenSearch did not become healthy." -ForegroundColor Red
    docker compose ps
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "OpenSearch is healthy." -ForegroundColor Green

# ------------------------------------------------------------
# 3. Start frontend
# ------------------------------------------------------------

Write-Host ""
Write-Host "[3/8] Starting frontend server..." -ForegroundColor Yellow

$frontendPort = Get-NetTCPConnection -LocalPort 5500 -State Listen -ErrorAction SilentlyContinue

if (-not $frontendPort) {

    Start-Process powershell.exe `
        -ArgumentList "-NoExit", "-Command", "Set-Location '$PROJECT_DIR'; python -m http.server 5500 --directory frontend" `
        -WindowStyle Normal

    Start-Sleep -Seconds 3
}

try {
    Invoke-WebRequest "http://localhost:5500/login.html" -UseBasicParsing -TimeoutSec 5 | Out-Null
    Write-Host "Frontend is running on port 5500." -ForegroundColor Green
}
catch {
    Write-Host "ERROR: Frontend server did not start." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

# ------------------------------------------------------------
# 4. Check cloudflared
# ------------------------------------------------------------

Write-Host ""
Write-Host "[4/8] Checking Cloudflare..." -ForegroundColor Yellow

if (-not (Test-Path $CLOUDFLARED)) {
    Write-Host "ERROR: cloudflared.exe not found:" -ForegroundColor Red
    Write-Host $CLOUDFLARED -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "cloudflared found." -ForegroundColor Green

# ------------------------------------------------------------
# 5. Start frontend Quick Tunnel
# ------------------------------------------------------------

Write-Host ""
Write-Host "[5/8] Starting frontend Cloudflare tunnel..." -ForegroundColor Yellow

$FRONTEND_OUT = "$env:TEMP\aicte_frontend_cloudflare_out.log"
$FRONTEND_ERR = "$env:TEMP\aicte_frontend_cloudflare_err.log"

Remove-Item $FRONTEND_OUT -Force -ErrorAction SilentlyContinue
Remove-Item $FRONTEND_ERR -Force -ErrorAction SilentlyContinue

$frontendTunnel = Start-Process `
    -FilePath $CLOUDFLARED `
    -ArgumentList "tunnel --url http://localhost:5500" `
    -RedirectStandardOutput $FRONTEND_OUT `
    -RedirectStandardError $FRONTEND_ERR `
    -PassThru `
    -WindowStyle Normal

$frontendUrl = $null

for ($i = 1; $i -le 30; $i++) {

    Start-Sleep -Seconds 1

    $logText = ""

    if (Test-Path $FRONTEND_OUT) {
        $logText += Get-Content $FRONTEND_OUT -Raw -ErrorAction SilentlyContinue
    }

    if (Test-Path $FRONTEND_ERR) {
        $logText += "`n" + (Get-Content $FRONTEND_ERR -Raw -ErrorAction SilentlyContinue)
    }

    $match = [regex]::Match(
        $logText,
        'https://[a-z0-9-]+\.trycloudflare\.com'
    )

    if ($match.Success) {
        $frontendUrl = $match.Value
        break
    }
}

if (-not $frontendUrl) {
    Write-Host "ERROR: Could not obtain frontend Cloudflare URL." -ForegroundColor Red

    Write-Host ""
    Write-Host "Cloudflare output:" -ForegroundColor Yellow

    if (Test-Path $FRONTEND_OUT) {
        Get-Content $FRONTEND_OUT -Tail 30
    }

    if (Test-Path $FRONTEND_ERR) {
        Get-Content $FRONTEND_ERR -Tail 30
    }

    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Frontend public URL:" -ForegroundColor Green
Write-Host $frontendUrl -ForegroundColor White

# ------------------------------------------------------------
# 6. Start API Quick Tunnel
# ------------------------------------------------------------

Write-Host ""
Write-Host "[6/8] Starting Action API Cloudflare tunnel..." -ForegroundColor Yellow

$API_OUT = "$env:TEMP\aicte_api_cloudflare_out.log"
$API_ERR = "$env:TEMP\aicte_api_cloudflare_err.log"

Remove-Item $API_OUT -Force -ErrorAction SilentlyContinue
Remove-Item $API_ERR -Force -ErrorAction SilentlyContinue

$apiTunnel = Start-Process `
    -FilePath $CLOUDFLARED `
    -ArgumentList "tunnel --url http://localhost:8002" `
    -RedirectStandardOutput $API_OUT `
    -RedirectStandardError $API_ERR `
    -PassThru `
    -WindowStyle Normal

$apiUrl = $null

for ($i = 1; $i -le 30; $i++) {

    Start-Sleep -Seconds 1

    $logText = ""

    if (Test-Path $API_OUT) {
        $logText += Get-Content $API_OUT -Raw -ErrorAction SilentlyContinue
    }

    if (Test-Path $API_ERR) {
        $logText += "`n" + (Get-Content $API_ERR -Raw -ErrorAction SilentlyContinue)
    }

    $match = [regex]::Match(
        $logText,
        'https://[a-z0-9-]+\.trycloudflare\.com'
    )

    if ($match.Success) {
        $apiUrl = $match.Value
        break
    }
}

if (-not $apiUrl) {
    Write-Host "ERROR: Could not obtain API Cloudflare URL." -ForegroundColor Red

    Write-Host ""
    Write-Host "Cloudflare output:" -ForegroundColor Yellow

    if (Test-Path $API_OUT) {
        Get-Content $API_OUT -Tail 30
    }

    if (Test-Path $API_ERR) {
        Get-Content $API_ERR -Tail 30
    }

    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Action API public URL:" -ForegroundColor Green
Write-Host $apiUrl -ForegroundColor White

# ------------------------------------------------------------
# 7. Automatically update frontend API URL and CORS
# ------------------------------------------------------------

Write-Host ""
Write-Host "[7/8] Updating public URL configuration..." -ForegroundColor Yellow

# ------------------------------------------------------------
# Update frontend API configuration
# ------------------------------------------------------------

$apiConfigText = Get-Content $API_CONFIG -Raw

$apiConfigText = [regex]::Replace(
    $apiConfigText,
    'BASE_URL:\s*"https://[a-z0-9-]+\.trycloudflare\.com"',
    'BASE_URL: "' + $apiUrl + '"'
)

Set-Content `
    -Path $API_CONFIG `
    -Value $apiConfigText `
    -Encoding UTF8

# ------------------------------------------------------------
# Update Action API CORS
# ------------------------------------------------------------

$actionApiText = Get-Content $ACTION_API -Raw

$corsRegex = 'allow_origin_regex=r"[^"]*"'

$escapedFrontendUrl = [regex]::Escape($frontendUrl)

$corsReplacement = 'allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$|'
$corsReplacement += $escapedFrontendUrl
$corsReplacement += '$"'

$actionApiText = [regex]::Replace(
    $actionApiText,
    $corsRegex,
    $corsReplacement
)

Set-Content `
    -Path $ACTION_API `
    -Value $actionApiText `
    -Encoding UTF8

Write-Host "Frontend API URL updated." -ForegroundColor Green
Write-Host "Action API CORS updated." -ForegroundColor Green

# ------------------------------------------------------------
# 8. Rebuild Action API and final checks
# ------------------------------------------------------------

Write-Host ""
Write-Host "[8/8] Rebuilding Action API..." -ForegroundColor Yellow

docker compose up -d --build action-api

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Action API rebuild failed." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "Waiting for Action API health..." -ForegroundColor Yellow

$apiHealthy = $false

for ($i = 1; $i -le 30; $i++) {

    $status = docker inspect action-api --format "{{.State.Health.Status}}" 2>$null

    if ($status -eq "healthy") {
        $apiHealthy = $true
        break
    }

    Start-Sleep -Seconds 2
}

if (-not $apiHealthy) {
    Write-Host "ERROR: Action API did not become healthy." -ForegroundColor Red
    docker compose ps
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Action API is healthy." -ForegroundColor Green

# ------------------------------------------------------------
# Final status
# ------------------------------------------------------------

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "       AICTE PROJECT STARTED" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""

Write-Host "PUBLIC WEBSITE:" -ForegroundColor Cyan
Write-Host $frontendUrl -ForegroundColor White

Write-Host ""
Write-Host "PUBLIC ACTION API:" -ForegroundColor Cyan
Write-Host $apiUrl -ForegroundColor White

Write-Host ""
Write-Host "LOCAL FRONTEND:" -ForegroundColor Cyan
Write-Host "http://localhost:5500" -ForegroundColor White

Write-Host ""
Write-Host "LOCAL ACTION API:" -ForegroundColor Cyan
Write-Host "http://localhost:8002" -ForegroundColor White

Write-Host ""
Write-Host "Docker status:" -ForegroundColor Cyan
docker compose ps

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host " Public URL is ready to share." -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""

Write-Host "IMPORTANT:" -ForegroundColor Yellow
Write-Host "Keep Docker Desktop and the Cloudflare processes running." -ForegroundColor Yellow
Write-Host "The public URL will change when Quick Tunnels are restarted." -ForegroundColor Yellow
Write-Host ""

Read-Host "Press Enter to close"
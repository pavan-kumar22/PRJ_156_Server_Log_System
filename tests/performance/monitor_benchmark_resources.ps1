
param(
    [int]$Events = 100,
    [int]$Workers = 5
)

$ErrorActionPreference = "Stop"

$python = Join-Path (Get-Location) ".venv\Scripts\python.exe"
$script = Join-Path (Get-Location) "tests\performance\test_ingestion_throughput_staged.py"

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$output = ".\performance_results\resources-$Events-$Workers-$timestamp.csv"
$stdout = ".\performance_results\resources-$Events-$Workers-$timestamp-benchmark.txt"
$stderr = ".\performance_results\resources-$Events-$Workers-$timestamp-errors.txt"

$containers = @(
    "prj156-benchmark-action-api-1",
    "prj156-benchmark-classifier-1",
    "prj156-benchmark-notification-1",
    "prj156-benchmark-opensearch-1",
    "prj156-benchmark-vector-1"
)

if (!(Test-Path $python)) { throw "Python executable not found: $python" }
if (!(Test-Path $script)) { throw "Benchmark script not found: $script" }

# Set workload size in the isolated benchmark script.
$content = Get-Content $script -Raw
$content = $content -replace '(?m)^TOTAL_EVENTS\s*=\s*\d+', "TOTAL_EVENTS = $Events"
$content = $content -replace '(?m)^WORKERS\s*=\s*\d+', "WORKERS = $Workers"
Set-Content -Path $script -Value $content -Encoding UTF8

# Validate that only the benchmark containers are running.
$running = docker ps --format "{{.Names}}"
foreach ($container in $containers) {
    if ($running -notcontains $container) {
        throw "Benchmark container is not running: $container"
    }
}

"Timestamp,Container,CPU_Percent,Memory_Usage,Memory_Percent" |
    Set-Content $output

Write-Host "Starting benchmark resource monitoring..."
Write-Host "Workload: $Events events, $Workers workers"
Write-Host "CSV: $output"

# Start benchmark and capture its output.
$process = Start-Process -FilePath $python `
    -ArgumentList "`"$script`"" `
    -PassThru -NoNewWindow `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr

try {
    while (!$process.HasExited) {
        $sampleTime = (Get-Date).ToUniversalTime().ToString("o")

        foreach ($container in $containers) {
            $line = docker stats --no-stream `
                --format "{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.MemPerc}}" `
                $container 2>$null

            if ($LASTEXITCODE -eq 0 -and $line) {
                $parts = $line -split ","
                if ($parts.Count -ge 4) {
                    "$sampleTime,$($parts[0]),$($parts[1]),$($parts[2]),$($parts[3])" |
                        Add-Content $output
                }
            }
        }

        Start-Sleep -Milliseconds 250
        $process.Refresh()
    }
}
finally {
    if (!$process.HasExited) {
        Stop-Process -Id $process.Id -Force
    }
}

$process.WaitForExit()
$process.Refresh()
$exitCode = $process.ExitCode

Write-Host "`nBenchmark exit code: $exitCode"
Write-Host "Resource samples: $output"
Write-Host "Benchmark output: $stdout"
Write-Host "Benchmark errors: $stderr"

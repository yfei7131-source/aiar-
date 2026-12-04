<#
.SYNOPSIS
  Launch the ZYD HALO SW-02 (IC01) companion runtime (and compiled Flutter Web UI if built).
.DESCRIPTION
  Reads optional API credentials strictly from local environment variables or an
  untracked local .env file. Never writes audio, images, or personal transcripts to disk.
  Pass -WithSimulator to also launch Window 02_FW's simulated glasses device (mock_glasses_device.py, v1.1.0)
  from interfaces/device_protocol/ (or HALO_PROTOCOL_DIR).
#>
param(
  [string]$ListenHost = "127.0.0.1",
  [int]$Port = 8780,
  [switch]$WithSimulator
)

$ErrorActionPreference = "Stop"
$AppRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent (Split-Path -Parent $AppRoot)
$env:PYTHONPATH = $AppRoot

# Load local untracked .env if present (never committed to Git)
$DotEnvPath = Join-Path $AppRoot ".env"
if (Test-Path $DotEnvPath) {
  Get-Content $DotEnvPath | ForEach-Object {
    $line = $_.Trim()
    if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
      $parts = $line.Split("=", 2)
      $k = $parts[0].Trim()
      $v = $parts[1].Trim()
      if ($k -and -not [Environment]::GetEnvironmentVariable($k)) {
        [Environment]::SetEnvironmentVariable($k, $v, "Process")
      }
    }
  }
}

$SimProc = $null
if ($WithSimulator) {
  $ProtoDir = if ($env:HALO_PROTOCOL_DIR) { $env:HALO_PROTOCOL_DIR } else { Join-Path $RepoRoot "interfaces\device_protocol" }
  $SimScript = Join-Path $ProtoDir "simulator\mock_glasses_device.py"
  if (-not (Test-Path $SimScript)) {
    throw "Window 02_FW simulator not found at $SimScript. Set HALO_PROTOCOL_DIR or checkout agent/fw-02."
  }
  Write-Host "Starting Window 02_FW simulated glasses device (v1.1.0): $SimScript" -ForegroundColor Yellow
  $SimProc = Start-Process -FilePath "python" -ArgumentList @($SimScript, "--ble-port", "18761", "--wifi-port", "18762") -PassThru -NoNewWindow
  Start-Sleep -Seconds 1
}

try {
  Write-Host "Starting ZYD HALO SW-02 (IC01) Companion Runtime on http://${ListenHost}:${Port}" -ForegroundColor Cyan
  Write-Host "API Docs : http://${ListenHost}:${Port}/api/docs"
  Write-Host "Web UI   : http://${ListenHost}:${Port}/ (when mobile/build/web is built)"
  Write-Host "Android  : adb reverse tcp:${Port} tcp:${Port}"
  python -m runtime.cli serve --host $ListenHost --port $Port
} finally {
  if ($SimProc -and -not $SimProc.HasExited) {
    Stop-Process -Id $SimProc.Id -Force -ErrorAction SilentlyContinue
  }
}

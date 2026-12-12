# Shared helpers. Dot-sourced by the other scripts; does nothing on its own.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$Dashboard = Join-Path $Root 'apps\dashboard'
$Port = if ($env:RANGERDANGER_PORT) { [int]$env:RANGERDANGER_PORT } else { 8420 }
$Url = "http://127.0.0.1:$Port"

$DataDir = Join-Path $Root 'data'
if ($env:RANGERDANGER_DATA) {
    $DataDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($env:RANGERDANGER_DATA)
    $env:RANGERDANGER_DATA = $DataDir  # absolute, so Python and PowerShell agree on it
}
$Database = Join-Path $DataDir 'rangerdanger.db'
$RunDir = Join-Path $DataDir 'run'
$PidFile = Join-Path $RunDir 'server.json'

function Exit-WithError([string]$Message) {
    # stderr, because start-mcp.ps1 must keep stdout for the protocol
    [Console]::Error.WriteLine("ERROR: $Message")
    exit 1
}

function Assert-Setup {
    if (-not (Test-Path -LiteralPath $Python)) { Exit-WithError 'RangerDanger is not set up yet. Run scripts\setup.ps1 first.' }
}

function Test-ServerProcess($Process) {
    $Process -and $Process.CommandLine -match 'rangerdanger(\.cli|\.exe"?)\s+serve\b'
}

# The server started by these scripts, or nothing. A reused process id does not match, because the command
# line, the start time and this copy's Python path are all checked.
function Get-Server {
    if (-not (Test-Path -LiteralPath $PidFile)) { return }
    try { $saved = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json } catch { return }
    if (-not $saved.pid) { return }
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$saved.pid)"
    if ((Test-ServerProcess $p) -and $p.CommandLine.Contains($Python) -and
        $p.CreationDate.ToUniversalTime().Ticks -eq [long]$saved.started) {
        [pscustomobject]@{ Id = [int]$saved.pid; Port = [int]$saved.port; Url = "http://127.0.0.1:$($saved.port)" }
    }
}

# cmd.exe (for the log file) starts .venv's python.exe, which is a launcher for the Python that does the work.
function Get-ServerProcessIds([int]$Id) {
    $Id
    Get-CimInstance Win32_Process -Filter "ParentProcessId=$Id" | Where-Object { Test-ServerProcess $_ } |
        ForEach-Object { Get-ServerProcessIds $_.ProcessId }
}

function Get-PortOwner([int]$Number) {
    Get-NetTCPConnection -State Listen -LocalPort $Number -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty OwningProcess
}

function Assert-PortFree {
    if ($owner = Get-PortOwner $Port) {
        Exit-WithError "Port $Port is already used by process $owner. Close that program, or set RANGERDANGER_PORT to a free port."
    }
}

# Starts the server in the background and waits until it answers.
function Start-Server([string[]]$ServerArgs) {
    Assert-PortFree
    if (-not (Test-Path -LiteralPath (Join-Path $Dashboard 'dist\index.html'))) {
        Write-Warning 'The dashboard is not built, so only the API will be available. Run scripts\setup.ps1 to build it.'
    }
    New-Item -ItemType Directory -Force -Path $RunDir | Out-Null
    $log = Join-Path $RunDir 'server.log'
    # Without Start-Process's own redirection, the server does not inherit this window's output handles.
    # Otherwise a program that captures this script's output would wait until the server stops.
    $command = "/d /c `"`"$Python`" -m rangerdanger.cli serve --no-browser $ServerArgs > `"$log`" 2>&1`""
    $p = Start-Process -FilePath $env:ComSpec -ArgumentList $command -WorkingDirectory $Root -WindowStyle Hidden -PassThru
    $started = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)").CreationDate
    if ($started) {
        @{ pid = $p.Id; port = $Port; started = $started.ToUniversalTime().Ticks } | ConvertTo-Json |
            Set-Content -LiteralPath $PidFile -Encoding ASCII
    }
    foreach ($i in 1..60) {
        if ($p.HasExited) { break }
        try { return Invoke-RestMethod "$Url/api/status" -TimeoutSec 2 } catch { Start-Sleep -Milliseconds 500 }
    }
    if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 15 | ForEach-Object { [Console]::Error.WriteLine($_) } }
    Exit-WithError "The server did not start. The full log is in $log"
}

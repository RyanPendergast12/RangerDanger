<#
.SYNOPSIS
Checks the installation. Never opens a COM port and never talks to the truck.
.PARAMETER CheckAi
Also ask the configured AI endpoint for its model list when AI is turned off in Settings.
#>
param([switch]$CheckAi)
. "$PSScriptRoot\_common.ps1"
$script:failed = 0
function Write-Check([string]$State, [string]$Name, [string]$Detail) {
    $color = @{ OK = 'Green'; WARN = 'Yellow'; FAIL = 'Red'; INFO = 'Gray' }[$State]
    Write-Host ('{0,-5}' -f $State) -ForegroundColor $color -NoNewline
    Write-Host "$Name`: $Detail"
    if ($State -eq 'FAIL') { $script:failed++ }
}

Write-Check INFO 'Windows' "$([Environment]::OSVersion.Version), PowerShell $($PSVersionTable.PSVersion)"
foreach ($tool in 'uv', 'node', 'npm') {
    if (Get-Command $tool -ErrorAction SilentlyContinue) { Write-Check OK $tool "$(& $tool --version)" }
    else { Write-Check WARN $tool 'not found; only setup needs it' }
}
if (-not (Test-Path -LiteralPath $Python)) {
    Write-Check FAIL 'Python environment' 'missing; run scripts\setup.ps1'
    exit 1
}
Write-Check OK 'Python' "$(& $Python --version)"
$version = & $Python -m rangerdanger.cli --version
if ($LASTEXITCODE) { Write-Check FAIL 'RangerDanger' 'does not start; run scripts\setup.ps1'; exit 1 }
Write-Check OK 'RangerDanger' $version

if (Test-Path -LiteralPath (Join-Path $Dashboard 'dist\index.html')) { Write-Check OK 'Dashboard' 'built' }
else { Write-Check WARN 'Dashboard' 'not built; run scripts\setup.ps1' }

# Opening the store writes to it, so this proves the database is writable.
& $Python -c 'from rangerdanger import config, store; store.Store(config.db_path()).run(''DELETE FROM settings WHERE 0'')'
if ($LASTEXITCODE) { Write-Check FAIL 'Database' "cannot write to $Database; see the error above" }
else { Write-Check OK 'Database' "writable at $Database" }

$server = Get-Server
$owner = Get-PortOwner $Port
if (-not $owner) { Write-Check OK "Port $Port" 'free' }
elseif ($server -and (Get-ServerProcessIds $server.Id) -contains $owner) { Write-Check OK "Port $Port" 'used by RangerDanger, which is running' }
elseif (Test-ServerProcess (Get-CimInstance Win32_Process -Filter "ProcessId=$owner")) {
    Write-Check WARN "Port $Port" "used by a RangerDanger server that these scripts did not start here (process $owner)"
} else { Write-Check FAIL "Port $Port" "used by another program (process $owner); close it or set RANGERDANGER_PORT" }

$text = (& $Python -m rangerdanger.cli ports) -join "`n"
$ports = if ($text.StartsWith('[')) { @(ConvertFrom-Json $text) | ForEach-Object { $_ } } else { @() }
foreach ($p in $ports) {
    $ids = if ($p.vid) { "USB VID $($p.vid) PID $($p.pid)" } else { 'no USB id' }
    Write-Check INFO 'Serial port' "$($p.port), $($p.description), $ids$(if ($p.likely_adapter) { ' (could be an OBD adapter)' })"
}
$candidates = @($ports | Where-Object likely_adapter)
if ($candidates.Count -gt 1) { Write-Check WARN 'Serial ports' "$($candidates.Count) ports could be an adapter; unplug the adapter, run this again, and pick the port that disappears" }
if ($ports | Where-Object { $_.vid -eq '0403' }) {
    # 0403 is FTDI: the chip in the Vgate vLinker FS USB and the OBDLink EX. A hint only: it does not identify an adapter.
    Write-Check INFO 'FTDI port' 'USB VID 0403 is FTDI, the maker code expected for the Vgate vLinker FS USB. It is a hint, not proof of what the adapter is.'
}
if ($ports) { Write-Check INFO 'Port sharing' 'FORScan or other programs may hold the port. Close them fully before starting a session.' }
if (-not ($ports | Where-Object likely_adapter)) {
    Write-Check INFO 'Adapter' 'none found; that is fine for the demo'
    # 0403 is FTDI, the USB chip in the OBDLink EX
    $broken = Get-CimInstance Win32_PnPEntity -Filter "PNPDeviceID LIKE 'USB\\VID_0403%' AND ConfigManagerErrorCode <> 0"
    if ($broken) {
        Write-Check WARN 'FTDI driver' 'an FTDI device is plugged in but has no working driver; see https://www.obdlink.com/support/ex/'
    }
}

# GET /models only: no question and no vehicle data is sent. Remote addresses follow the privacy setting.
$ai = & $Python -c 'import json, sys; from rangerdanger import config, store; from rangerdanger.ai.assistant import Assistant; s = store.Store(config.db_path()); print(json.dumps(Assistant(s).status() if s.settings()[''ai_enabled''] or sys.argv[1] == ''True'' else {}))' "$CheckAi" | ConvertFrom-Json
if (-not $ai.base_url) { Write-Check INFO 'AI assistant' 'turned off (optional); doctor.ps1 -CheckAi tests the endpoint anyway' }
elseif ($ai.reachable) { Write-Check OK 'AI assistant' "$($ai.base_url) answers; model: $($ai.model)" }
else { Write-Check WARN 'AI assistant' "$($ai.base_url) is not usable ($($ai.error)). RangerDanger works without it" }

if ($script:failed) { Write-Host "`n$($script:failed) problem(s) need fixing."; exit 1 }
Write-Host "`nNo blocking problems."
exit 0

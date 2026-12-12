<#
.SYNOPSIS
Starts the dashboard with a simulated truck. All data from it is synthetic.
.PARAMETER Scenario
Fault to simulate, for example vacuum_leak or overheating.
.PARAMETER Speed
1 is real time, 10 is ten times faster, 0 is as fast as possible.
#>
param(
    [string]$Scenario = 'intermittent_electrical',
    [ValidateRange(0, 60)][double]$Speed = 1,
    [switch]$NoBrowser
)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
if ($running = Get-Server) {
    Write-Host "RangerDanger is already running at $($running.Url). Run scripts\stop.ps1 first to change the scenario."
    exit 0
}
Assert-PortFree
$known = & $Python -c 'from rangerdanger.simulator.scenarios import SCENARIOS; print(*SCENARIOS)'
if ($LASTEXITCODE) { Exit-WithError 'RangerDanger does not start. Run scripts\setup.ps1.' }
if (($known -split ' ') -cnotcontains $Scenario) { Exit-WithError "Unknown scenario '$Scenario'. Choose one of: $($known -replace ' ', ', ')" }

$sessions = & $Python -c 'from rangerdanger import config, store; print(store.Store(config.db_path()).one(''SELECT COUNT(*) n FROM sessions WHERE vehicle_id=?'', store.SIM_VEHICLE)[''n''])'
if ($LASTEXITCODE) { Exit-WithError "Cannot open the database at $Database" }
if ([int]$sessions -eq 0) {
    Write-Host 'First start: creating two weeks of synthetic history. This can take a minute...'
    & $Python -m rangerdanger.cli seed-history | Out-Null
    if ($LASTEXITCODE) { Exit-WithError 'Could not create the synthetic history; see the message above.' }
}
Start-Server @('--demo', $Scenario, '--speed', $Speed.ToString([cultureinfo]::InvariantCulture)) | Out-Null
Write-Host "Demo running at $Url (scenario: $Scenario). Everything from the simulated truck is synthetic."
Write-Host 'Stop it with scripts\stop.ps1'
if (-not $NoBrowser) { Start-Process $Url }

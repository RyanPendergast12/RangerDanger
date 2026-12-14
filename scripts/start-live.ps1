<#
.SYNOPSIS
Starts the dashboard and reads from a real adapter. Read-only. Not yet tested on a real truck.
.PARAMETER Port
The adapter's COM port, for example COM5. scripts\doctor.ps1 lists the ports.
.PARAMETER ConfirmParked
States that the vehicle is parked and ventilated, and skips the question.
#>
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^COM\d{1,3}$')][Alias('Port')][string]$ComPort,
    [switch]$ConfirmParked,
    [switch]$NoBrowser
)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
$ComPort = $ComPort.ToUpperInvariant()
if ($running = Get-Server) { Exit-WithError "RangerDanger is already running at $($running.Url). Run scripts\stop.ps1 first." }
$text = (& $Python -m rangerdanger.cli ports) -join "`n"
$ports = if ($text.StartsWith('[')) { @(ConvertFrom-Json $text) | ForEach-Object { $_.port } } else { @() }
if ($ports -notcontains $ComPort) {
    Exit-WithError "$ComPort was not found. Ports on this computer: $(if ($ports) { $ports -join ', ' } else { 'none' }). Plug the adapter in and run scripts\doctor.ps1."
}

Write-Host @'
Before you connect:
  - The truck is parked on level ground, in Park (or Neutral with a manual), with the parking brake on.
  - You are outdoors, or the garage door is fully open. Exhaust gas can kill.
  - The cable is clear of the pedals and steering. Never use this computer while driving.
  - RangerDanger only reads. It has not been tested on a real truck yet. If anything behaves oddly,
    run scripts\stop.ps1, turn the key off and unplug the adapter.
'@
if (-not $ConfirmParked) {
    try { $answer = Read-Host 'Type PARKED to continue' } catch { $answer = '' }
    if ($answer -ne 'PARKED') { Exit-WithError 'Not confirmed, so nothing was started.' }
}

$status = Start-Server @('--live', $ComPort, '--confirm-parked')
Write-Host "Dashboard running at $Url. Waiting for the truck to answer on $ComPort..."
$adapter = $null
$why = ''
foreach ($i in 1..30) {
    Start-Sleep -Seconds 1
    try {
        $now = Invoke-RestMethod "$Url/api/status" -TimeoutSec 5
        $id = if ($now.session) { $now.session } else { $status.session }
        if (-not $id) { break }
        $session = Invoke-RestMethod "$Url/api/sessions/$id" -TimeoutSec 5
        $why = ($session.events | Where-Object kind -eq 'disconnect' | Select-Object -Last 1).data.detail
        $adapter = $session.adapter
        if ($adapter -or -not $now.running) { break }
    } catch { $why = $_.Exception.Message }
}
if ($adapter) { Write-Host "Connected to $adapter. Recording." }
else {
    Write-Warning "No data from the truck yet. $why"
    Write-Host 'Turn the key to On and check that the adapter is fully seated. If the dashboard shows that the session ended, run scripts\stop.ps1 and start again.'
}
Write-Host 'Stop with scripts\stop.ps1 before you unplug the adapter.'
if (-not $NoBrowser) { Start-Process $Url }

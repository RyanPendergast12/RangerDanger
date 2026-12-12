<#
.SYNOPSIS
Stops the server that start-demo.ps1 or start-live.ps1 started. Leaves every other process alone.
#>
. "$PSScriptRoot\_common.ps1"
$server = Get-Server
if (-not $server) {
    if (Test-Path -LiteralPath $PidFile) { Remove-Item -LiteralPath $PidFile }
    Write-Host 'No RangerDanger server started by these scripts is running.'
    exit 0
}
# Let the recording close and release the COM port first.
try { Invoke-RestMethod "$($server.Url)/api/session/stop" -Method Post -TimeoutSec 20 | Out-Null }
catch { Write-Warning "The session could not be closed cleanly: $($_.Exception.Message)" }
$ids = @(Get-ServerProcessIds $server.Id)
[array]::Reverse($ids)  # the worker before its launcher
foreach ($id in $ids) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
Wait-Process -Id $ids -Timeout 10 -ErrorAction SilentlyContinue
if (Get-Server) { Exit-WithError "Process $($server.Id) did not stop." }
Remove-Item -LiteralPath $PidFile
Write-Host 'RangerDanger stopped.'

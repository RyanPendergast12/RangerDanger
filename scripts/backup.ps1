<#
.SYNOPSIS
Copies the database to data\backups. Works while RangerDanger is running.
#>
. "$PSScriptRoot\_common.ps1"
Assert-Setup
if (-not (Test-Path -LiteralPath $Database)) { Exit-WithError "There is no database to back up at $Database" }
$file = & $Python -m rangerdanger.cli backup
if ($LASTEXITCODE -or -not $file) { Exit-WithError 'The backup failed; see the message above.' }
Write-Host "Backup written to $file"
Write-Host 'It contains your vehicle data. Do not attach it to a public issue.'

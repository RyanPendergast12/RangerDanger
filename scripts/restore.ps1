<#
.SYNOPSIS
Replaces the database with a backup. Keeps a copy of the current one first.
#>
param([Parameter(Mandatory = $true)][string]$File)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
if (-not (Test-Path -LiteralPath $File -PathType Leaf)) { Exit-WithError "Backup not found: $File" }
$File = (Resolve-Path -LiteralPath $File).ProviderPath
if ($File -eq $Database) { Exit-WithError 'That file is the current database, not a backup.' }
if ($running = Get-Server) { Exit-WithError "RangerDanger is running at $($running.Url). Run scripts\stop.ps1 first." }

# immutable: reading the backup must not create or change files next to it
& $Python -c @'
import pathlib, sqlite3, sys
f = pathlib.Path(sys.argv[1])
wal = pathlib.Path(str(f) + '-wal')
if wal.exists() and wal.stat().st_size:
    sys.exit('it has a -wal file next to it, so it was copied from a running database and is incomplete')
try:
    db = sqlite3.connect(f.as_uri() + '?immutable=1', uri=True)
    ok = db.execute('PRAGMA integrity_check').fetchone()[0]
    tables = {r[0] for r in db.execute('SELECT name FROM sqlite_master')}
except sqlite3.DatabaseError as exc:
    sys.exit(str(exc))
if ok != 'ok' or not {'vehicles', 'sessions', 'samples', 'settings'} <= tables:
    sys.exit('it is damaged or is not a RangerDanger database')
'@ $File
if ($LASTEXITCODE) { Exit-WithError 'That file cannot be restored; the reason is above. Nothing was changed.' }

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
if (Test-Path -LiteralPath $Database) {
    # Fails if any process has the database open, however it was started (server, MCP client, command line).
    try { [IO.File]::Open($Database, 'Open', 'ReadWrite', 'None').Close() }
    catch { Exit-WithError "The database is in use. Stop RangerDanger and any AI client that uses its MCP server, then try again. ($($_.Exception.InnerException.Message))" }
    # Opening and closing it moves writes that a crash left in -wal into the main file, when it is healthy.
    & $Python -c 'import contextlib, sqlite3, sys
with contextlib.suppress(sqlite3.Error), contextlib.closing(sqlite3.connect(sys.argv[1])) as db: db.execute(''SELECT * FROM sqlite_master'').fetchall()' $Database
    $backups = Join-Path $DataDir 'backups'
    New-Item -ItemType Directory -Force -Path $backups | Out-Null
    $safety = Join-Path $backups "before-restore-$(Get-Date -Format 'yyyyMMdd-HHmmss-fff').db"
    # A plain copy also works when the current database is damaged.
    Copy-Item -LiteralPath $Database -Destination $safety
    if (Test-Path -LiteralPath "$Database-wal") { Copy-Item -LiteralPath "$Database-wal" -Destination "$safety-wal" }
    Write-Host "The current database was copied to $safety"
}
$incoming = "$Database.incoming"
Copy-Item -LiteralPath $File -Destination $incoming -Force
foreach ($extra in "$Database-wal", "$Database-shm") { if (Test-Path -LiteralPath $extra) { Remove-Item -LiteralPath $extra -Force } }
if (Test-Path -LiteralPath $Database) { [IO.File]::Replace($incoming, $Database, [NullString]::Value) }
else { Move-Item -LiteralPath $incoming -Destination $Database }
Write-Host "Restored $File"

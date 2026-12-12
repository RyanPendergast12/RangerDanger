<#
.SYNOPSIS
Installs RangerDanger's Python and dashboard dependencies inside this folder. Safe to run again.
.DESCRIPTION
Writes only to .venv, data\cache and apps\dashboard. Installs no drivers or programs and changes no Windows settings.
#>
param([switch]$SkipDashboard)
. "$PSScriptRoot\_common.ps1"

$missing = @()
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    $missing += "uv is missing. Install it with:  winget install --id astral-sh.uv -e`n       or see https://docs.astral.sh/uv/getting-started/installation/"
}
if (-not $SkipDashboard) {
    $node = Get-Command node -ErrorAction SilentlyContinue
    $nodeHelp = "Install it with:  winget install --id OpenJS.NodeJS.LTS -e`n       or see https://nodejs.org/"
    if (-not $node -or -not (Get-Command npm -ErrorAction SilentlyContinue)) {
        $missing += "Node.js is missing. $nodeHelp"
    } else {
        $v = [version]((& node --version).TrimStart('v') -replace '-.*$', '')
        if ($v -lt [version]'20.19' -or ($v.Major -eq 22 -and $v.Minor -lt 12) -or $v.Major -eq 21) {
            $missing += "Node.js $v is too old; the dashboard needs 20.19, 22.12 or newer. $nodeHelp"
        }
    }
}
if ($missing) { Exit-WithError (($missing -join "`n       ") + "`n       Then open a new PowerShell window and run setup again.") }
if (Get-Server) { Exit-WithError 'RangerDanger is running. Run scripts\stop.ps1 first.' }

$cache = Join-Path $Root 'data\cache'
$env:UV_CACHE_DIR = Join-Path $cache 'uv'
$env:UV_PYTHON_DOWNLOADS = 'never'  # uv would install Python outside this folder
$env:npm_config_cache = Join-Path $cache 'npm'
Push-Location $Root
try {
    Write-Host 'Installing Python packages...'
    & uv sync --locked
    if ($LASTEXITCODE) {
        Exit-WithError 'uv sync failed; see the message above. If no Python 3.12 or newer was found, run:  uv python install 3.12'
    }
    if ($SkipDashboard) {
        Write-Host 'Skipped the dashboard.'
    } elseif (-not (Test-Path -LiteralPath (Join-Path $Dashboard 'package-lock.json'))) {
        Exit-WithError 'apps\dashboard\package-lock.json is missing, so the dashboard cannot be built.'
    } else {
        Set-Location $Dashboard
        Write-Host 'Installing dashboard packages...'
        & npm ci
        if ($LASTEXITCODE) { Exit-WithError 'npm ci failed; see the message above.' }
        Write-Host 'Building the dashboard...'
        & npm run build
        if ($LASTEXITCODE) { Exit-WithError 'The dashboard build failed; see the message above.' }
    }
} finally { Pop-Location }
Write-Host "`nSetup finished. Next: scripts\doctor.ps1, then scripts\start-demo.ps1"

<#
.SYNOPSIS
Runs the lint and test suites. -EndToEnd also runs the browser tests, which need Playwright's Chromium.
#>
param([switch]$SkipDashboard, [switch]$EndToEnd)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
$script:failures = @()
function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Host "`n== $Name"
    & $Command
    if ($LASTEXITCODE) { $script:failures += $Name }
}
Push-Location $Root
try {
    Invoke-Step 'ruff' { & $Python -m ruff check src tests }
    Invoke-Step 'pytest' { & $Python -m pytest }
    if (-not $SkipDashboard) {
        if (-not (Test-Path -LiteralPath (Join-Path $Dashboard 'node_modules'))) { Exit-WithError 'Dashboard packages are missing. Run scripts\setup.ps1, or use -SkipDashboard.' }
        Set-Location $Dashboard
        Invoke-Step 'dashboard typecheck' { & npm run typecheck }
        Invoke-Step 'dashboard build' { & npm run build }
        if ($EndToEnd) { Invoke-Step 'dashboard end-to-end' { & npm run e2e } }
    }
} finally { Pop-Location }
if ($script:failures) { Exit-WithError "Failed: $($script:failures -join ', ')" }
Write-Host "`nAll checks passed."
exit 0

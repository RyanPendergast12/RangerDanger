<#
.SYNOPSIS
Runs the MCP server on stdio, for an MCP client to launch. Nothing but the protocol may go to stdout.
#>
. "$PSScriptRoot\_common.ps1"
Assert-Setup
# Start-Process hands over stdin and stdout untouched; a normal call could re-encode them.
$p = Start-Process -FilePath $Python -ArgumentList '-m', 'rangerdanger.cli', 'mcp' -WorkingDirectory $Root -NoNewWindow -PassThru
$null = $p.Handle  # keeps the exit code readable
$p.WaitForExit()
exit $p.ExitCode

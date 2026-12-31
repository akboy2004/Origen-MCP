# Local setup only. No downloads, no elevated rights, no client modification.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$node = (Get-Command node -CommandType Application -ErrorAction Stop).Source
$major = & $node -p 'Number(process.versions.node.split(".")[0])'
if ([int]$major -lt 22) { throw 'Node.js 22 or later is required.' }
$entry = Join-Path $root 'src\cli.mjs'
$cfg = if ($env:ORIGEN_CONFIG) { $env:ORIGEN_CONFIG } else { Join-Path $HOME '.origen-mcp\config.json' }
if (!(Test-Path -LiteralPath $cfg)) { & $node $entry init --config $cfg; if ($LASTEXITCODE) { throw 'Configuration initialization failed.' } }
& $node $entry doctor --config $cfg
if ($LASTEXITCODE) { throw 'Diagnostics failed.' }
Write-Host 'Copy the appropriate configuration into your AI client. Existing client files are untouched.'
& $node $entry client-config generic --config $cfg

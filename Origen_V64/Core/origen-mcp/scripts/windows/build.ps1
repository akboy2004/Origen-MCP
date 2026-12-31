param([Parameter(Mandatory=$true)][string]$Compiler)
$ErrorActionPreference = 'Stop'
$compilerPath = (Resolve-Path -LiteralPath $Compiler).Path
if ([IO.Path]::GetFileName($compilerPath) -ne 'ISCC.exe') { throw 'Supply trusted Inno Setup ISCC.exe' }
& $compilerPath (Join-Path $PSScriptRoot 'origen.iss')
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed' }
$artifact = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'dist\Origen-MCP-0.34.0-Windows-Setup.exe'
if (!(Test-Path -LiteralPath $artifact -PathType Leaf)) { throw 'Installer not generated' }
Get-FileHash -LiteralPath $artifact -Algorithm SHA256

# Explicit opt-in, current Windows account, no elevation or network changes.
[CmdletBinding(SupportsShouldProcess=$true)]
param(
  [Parameter(Mandatory=$true)][string]$Python,
  [Parameter(Mandatory=$true)][string]$Config,
  [ValidatePattern('^Origen-MCP-[A-Za-z0-9-]{1,40}$')][string]$TaskName = 'Origen-MCP-LocalSupervisor'
)
$ErrorActionPreference = 'Stop'
if (-not [IO.Path]::IsPathRooted($Python) -or -not [IO.Path]::IsPathRooted($Config)) { throw 'Absolute local paths required' }
$Python = (Resolve-Path -LiteralPath $Python).ProviderPath
$Config = (Resolve-Path -LiteralPath $Config).ProviderPath
$Supervisor = Join-Path $PSScriptRoot 'host_supervisor.py'
foreach ($path in @($Python,$Config,$Supervisor)) {
  if ($path.Contains('"') -or $path -match '[\r\n]' -or -not (Test-Path -LiteralPath $path -PathType Leaf)) { throw 'Invalid local file path' }
}
if ([IO.Path]::GetExtension($Python) -ne '.exe') { throw 'Python executable required' }
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) { throw 'Task exists; refusing overwrite' }
$Identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$Action = New-ScheduledTaskAction -Execute $Python -Argument ('"{0}" run --config "{1}"' -f $Supervisor,$Config) -WorkingDirectory $PSScriptRoot
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $Identity
$Principal = New-ScheduledTaskPrincipal -UserId $Identity -LogonType Interactive -RunLevel Limited
$Settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
if ($PSCmdlet.ShouldProcess($TaskName,'Register local supervisor at user logon')) {
  Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Description 'Local reviewed Origen MCP supervisor; no tunnel or automatic tool replay.'
}

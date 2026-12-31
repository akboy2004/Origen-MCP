# Local test kit. No installation, no admin elevation, no changes to the real Unity project.
param([ValidateSet('Prepare','Managed','Collect')][string]$Phase='Prepare',[string]$Config,[string]$JobId,[switch]$Closed,[string]$WsbExe,[string]$WsbSha256)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows Sandbox requires Windows.' }
$node = (Get-Command node -CommandType Application -ErrorAction Stop).Source
$major = & $node -p 'Number(process.versions.node.split(".")[0])'
if ([int]$major -lt 22) { throw 'Install Node.js 22 or newer from the official source.' }
$entry = Join-Path (Split-Path -Parent $PSScriptRoot) 'src\cli.mjs'
function Invoke-Origen([string[]]$Command) {
    $result = & $node $entry @Command
    if ($LASTEXITCODE -ne 0) { throw ('Origen CLI failed: ' + $Command[0]) }
    return ($result -join "`n")
}
if ($Phase -eq 'Prepare' -or $Phase -eq 'Managed') {
    if ($Phase -eq 'Managed' -and (!$WsbExe -or $WsbSha256 -notmatch '^[a-fA-F0-9]{64}$')) { throw 'Managed phase requires a reviewed canonical Microsoft wsb.exe and its SHA-256. No VM started.' }
    $edition = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').EditionID
    if ($edition -like 'Core*') { throw 'Windows Sandbox is not supported on Windows Home. No fallback was run.' }
    try { $feature = Get-WindowsOptionalFeature -Online -FeatureName 'Containers-DisposableClientVM' -ErrorAction Stop; if ($feature.State -ne 'Enabled') { throw 'Windows Sandbox feature is not enabled; see Microsoft install documentation.' } } catch { Write-Warning ('Feature status unavailable or disabled: ' + $_.Exception.Message); Write-Warning 'Check Windows Features and virtualization locally before opening the job.' }
    $root = Join-Path $env:LOCALAPPDATA ('OrigenSandboxTest-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $root | Out-Null
    $project = Join-Path $root 'TestProject'
    New-Item -ItemType Directory -Path (Join-Path $project 'Assets') | Out-Null
    New-Item -ItemType Directory -Path (Join-Path $project 'ProjectSettings') | Out-Null
    [IO.File]::WriteAllText((Join-Path $project 'ProjectSettings\ProjectVersion.txt'),'m_EditorVersion: sandbox-test-only')
    $Config = Join-Path $root 'config.json'
    Invoke-Origen @('init','--config',$Config) | Out-Null
    Invoke-Origen @('project-bind',$project,'write','--reviewed','--config',$Config) | Out-Null
    Invoke-Origen @('sandbox-mode','on','--reviewed','--config',$Config) | Out-Null
    $job = (Invoke-Origen @('sandbox-smoke','--reviewed','--config',$Config)) | ConvertFrom-Json
    $verified = (Invoke-Origen @('sandbox-verify',$job.jobId,'--config',$Config)) | ConvertFrom-Json
    $escaped = $Config.Replace("'","''")
    Write-Host ('Test config: ' + $Config)
    Write-Host ('Test job ID: ' + $job.jobId)
    Write-Host ('Job directory: ' + (Split-Path -Parent $verified.configPath))
    if ($Phase -eq 'Managed') {
        Write-Host 'Starting explicitly reviewed Microsoft WSB workflow. Do not alter mappings or security settings.'
        $managed = Invoke-Origen @('sandbox-run',$job.jobId,$WsbExe,$WsbSha256.ToLowerInvariant(),'--reviewed','--config',$Config)
        Write-Host $managed
        Write-Host 'Confirm the exact VM is stopped locally before collecting. Do not reopen the job.'
    } else {
        Write-Host 'Prepared only. No sandbox or host code has been executed.'
        Write-Host ('Open this WSB file using File Explorer: ' + $verified.configPath)
        Write-Host 'Wait for the guest runner completion message, then CLOSE the entire Windows Sandbox window and confirm disposal.'
    }
    Write-Host 'After VM disposal, run the following command from the extracted source root:'
    Write-Host (".\scripts\windows-sandbox-check.ps1 -Phase Collect -Config '$escaped' -JobId '$($job.jobId)' -Closed")
} else {
    if (!$Closed -or !$Config -or !$JobId) { throw 'Supply original Config, JobId and -Closed only after closing the entire VM.' }
    $r = (Invoke-Origen @('sandbox-collect',$JobId,'--closed','--reviewed','--config',$Config)) | ConvertFrom-Json
    $r | ConvertTo-Json -Depth 12
    if ($r.guestStatus -ne 'completed' -or $r.exitCode -ne 0 -or $r.streams.stdout.encoding -ne 'utf-8' -or $r.streams.stdout.data -notmatch 'ORIGEN_SMOKE: read-only mapping blocked write; no default route; guest scratch write succeeded') { throw 'Sandbox smoke result failed or incomplete. Do not mark native isolation verified.' }
    Write-Host 'Smoke checks reported success and mapped inputs were unchanged. This is a local functional check, not a security attestation.'
}

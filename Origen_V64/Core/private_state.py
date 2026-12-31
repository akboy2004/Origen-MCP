"""Local state checks. Windows checks are read-only and never change ACLs."""
import os
from pathlib import Path
import subprocess

_ACL = r"""
$ErrorActionPreference = 'Stop'
$me = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$allowed = @($me,'S-1-5-18','S-1-5-32-544')
$item = Get-Item -Force -LiteralPath $env:ORIGEN_STATE_DIR
if (!$item.PSIsContainer) {exit 1}
$paths = @($item)
foreach ($name in @('registry.db','audit.db','materials.db','studio.db','cache')) {
    $candidate = Join-Path $item.FullName $name
    if (Test-Path -LiteralPath $candidate) {
        $paths += Get-Item -Force -LiteralPath $candidate
    }
}
foreach ($path in $paths) {
    if ($path.Attributes -band [IO.FileAttributes]::ReparsePoint) {exit 1}
    $acl = Get-Acl -LiteralPath $path.FullName
    if ($allowed -notcontains $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value) {exit 1}
    $rules = $acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
    if ($rules.Count -eq 0) {exit 1}
    foreach ($rule in $rules) {
        if ($rule.AccessControlType -eq 'Allow' -and $allowed -notcontains $rule.IdentityReference.Value) {exit 1}
    }
}
exit 0
"""


def ensure_private(p):
    if not p.is_absolute() or (os.name=='nt' and len(p.drive)!=2):
        raise ValueError("Only a local absolute state directory is supported")
    if not p.is_dir() or p.is_symlink() or p.resolve()!=p:
        raise ValueError("State directory must exist and contain no links")
    if os.name=='nt':
        import ctypes
        buf=ctypes.create_unicode_buffer(32768)
        n=ctypes.windll.kernel32.GetSystemDirectoryW(buf,len(buf))
        if not 0<n<len(buf):raise PermissionError("System directory unavailable")
        system=Path(buf.value)
        ps=system/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP','USERPROFILE','LOCALAPPDATA') if k in os.environ}
        env.update(ORIGEN_STATE_DIR=str(p),PATH=str(system),PSModulePath=str(ps.parent/'Modules'))
        proc=subprocess.run([str(ps),'-NoLogo','-NoProfile','-NonInteractive','-Command',_ACL],env=env,
                            cwd=system,timeout=12,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if proc.returncode:raise PermissionError("Owner-only local state ACL required")
    elif p.stat().st_uid!=os.getuid() or p.stat().st_mode & 0o077:
        raise PermissionError("Owner-only state directory required")
    return p

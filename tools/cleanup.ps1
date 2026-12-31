# Executed by the optional Windows uninstaller, subject to standard PowerShell policy.
param([Parameter(Mandatory=$true)][string]$Digest)
$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:LOCALAPPDATA 'Origen-Setup-V64'
$package = Join-Path $folder 'Origen_MCP_V64.zip'
function Confirm-OrigenFolder([string]$Dir) {
    $item = Get-Item -LiteralPath $Dir -Force
    if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Unexpected directory' }
}
Confirm-OrigenFolder $folder
if ((Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash -ne $Digest) { throw 'Archive mismatch' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($package)
$folders = @{}
try {
    foreach ($entry in $zip.Entries) {
        $path = Join-Path $folder $entry.FullName
        $dir = Split-Path -LiteralPath $path
        while ($dir -and $dir -ne $folder) {
            if (Test-Path -LiteralPath $dir) {
                Confirm-OrigenFolder $dir
                $folders[$dir] = 1
            }
            $dir = Split-Path -LiteralPath $dir
        }
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        if ((Get-Item -Force -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        $stream = $entry.Open()
        try { $expected = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash }
        finally { $stream.Dispose() }
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -eq $expected) {
            Remove-Item -LiteralPath $path
        }
    }
} finally { $zip.Dispose() }
foreach ($dir in ($folders.Keys | Sort-Object -Descending)) {
    if (!(Get-ChildItem -Force -LiteralPath $dir)) { [IO.Directory]::Delete($dir) }
}

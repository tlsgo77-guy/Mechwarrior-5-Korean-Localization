# Builds the Korean mod (table + fonts -> build\MW5KR) and the launcher (bin\MW5KRLauncher.exe).
#   powershell -ExecutionPolicy Bypass -File .\build.ps1 [-GameDir <folder>] [-LauncherOnly]
# Needs python (the mod is built by tools\build_mod.py, which reads the English text of the
# installed game) and the .NET Framework compiler that ships with Windows. Nothing is installed.
# (ASCII only on purpose: Windows PowerShell 5.1 reads BOM-less scripts as ANSI.)
param(
    [string]$GameDir = 'C:\Program Files (x86)\Steam\steamapps\common\MechWarrior 5 Mercenaries',
    [switch]$LauncherOnly
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { throw "csc.exe not found: $csc" }
if (-not (Test-Path (Join-Path $GameDir 'MechWarrior.exe'))) { throw "MechWarrior 5 not found at $GameDir (use -GameDir)" }
$bin = Join-Path $root 'bin'
New-Item -ItemType Directory -Force $bin | Out-Null

if (-not $LauncherOnly) {
    Write-Host 'Building the mod (tools\build_mod.py) ...'
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'python not found (needed to build the Korean table and the pak)' }
    & python -X utf8 (Join-Path $root 'tools\build_mod.py') --game $GameDir --out (Join-Path $root 'build')
    if ($LASTEXITCODE -ne 0) { throw 'Mod build failed' }
}

Write-Host 'Building MW5KRLauncher.exe ...'
& $csc /nologo /target:winexe /optimize+ /warn:4 /platform:anycpu /codepage:65001 `
    "/out:$(Join-Path $bin 'MW5KRLauncher.exe')" `
    "/win32manifest:$(Join-Path $root 'launcher\app.manifest')" `
    /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.Core.dll `
    /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Web.Extensions.dll `
    (Join-Path $root 'launcher\Launcher.cs')
if ($LASTEXITCODE -ne 0) { throw 'Launcher build failed' }
Write-Host "Done: $bin, $(Join-Path $root 'build\MW5KR')"

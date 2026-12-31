# Installs the Korean mod and the language launcher for MechWarrior 5: Mercenaries.
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 [-GameDir <folder>] [-NoBuild] [-NoShortcut] [-DryRun]
# From a release package (no tools\ folder) the built mod and launcher in build\ and bin\ are installed as they are.
# Nothing that Steam installed is changed. Added to the game folder: MW5KRLauncher.exe and
# MW5Mercs\Mods\MW5KR\. Edited: MW5Mercs\Mods\modlist.json (the game's own mod list, one entry) and
# LanguageCulture in the user's GameUserSettings.ini. uninstall.ps1 reverses it.
# -DryRun prints what would be done and stops before anything is built, copied or set.
# (ASCII only on purpose: Windows PowerShell 5.1 reads BOM-less scripts as ANSI.)
param(
    [string]$GameDir = 'C:\Program Files (x86)\Steam\steamapps\common\MechWarrior 5 Mercenaries',
    [switch]$NoBuild,         # install what is in build\ and bin\ as it is
    [switch]$NoShortcut,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $root 'install-common.ps1')
# a release package has no tools\ folder: it carries the built mod and launcher and installs them as they are
if (-not (Test-Path (Join-Path $root 'tools\build_mod.py'))) { $NoBuild = $true }

function Step($text) { Write-Host "[install] $text" }

if (-not (Test-Path (Join-Path $GameDir 'MechWarrior.exe'))) { throw "MechWarrior 5 not found at $GameDir (use -GameDir)" }
if (Get-Process -Name $GameProcess -ErrorAction SilentlyContinue) { throw 'MechWarrior 5 is running. Close the game first.' }
if (Get-Process -Name 'MW5KRLauncher' -ErrorAction SilentlyContinue) { throw 'The language launcher is open. Close it first.' }

$modsDir = Join-Path $GameDir 'MW5Mercs\Mods'
$modDir = Join-Path $modsDir $ModName
$modList = Join-Path $modsDir 'modlist.json'
$builtMod = Join-Path $root "build\$ModName"
$builtPak = Join-Path $builtMod "Paks\$ModName.pak"
$builtExe = Join-Path $root "bin\$LauncherName"
$installedExe = Join-Path $GameDir $LauncherName
$settings = Get-SettingsPath
$shortcut = Join-Path ([Environment]::GetFolderPath('Desktop')) "$ShortcutLabel.lnk"

if ($DryRun) {
    function Compare-Installed($source, $installed) {
        if (-not (Test-Path -LiteralPath $source)) { return 'not built yet' }
        if (-not (Test-Path -LiteralPath $installed)) { return 'nothing installed there' }
        if ((Get-FileHash -LiteralPath $source).Hash -eq (Get-FileHash -LiteralPath $installed).Hash) { return 'same as installed' }
        return 'DIFFERS from installed'
    }
    Step 'DRY RUN: nothing is built, copied or set'
    Step "game folder: $GameDir (version $(Get-GameVersion $GameDir))"
    if (-not $NoBuild) { Step 'would build first (build.ps1): the table for this game version, the pak, the launcher' }
    Step "mod pak  <- $builtPak ($(Compare-Installed $builtPak (Join-Path $modDir "Paks\$ModName.pak")))"
    Step "mod.json <- $(Join-Path $builtMod 'mod.json') ($(Compare-Installed (Join-Path $builtMod 'mod.json') (Join-Path $modDir 'mod.json')))"
    Step "launcher <- $builtExe -> $installedExe ($(Compare-Installed $builtExe $installedExe))"
    Step "mod list: $modList would get the entry $ModName (enabled)"
    Step "language: LanguageCulture in $settings is now '$(Get-GameLanguage $settings)', would be set to ko-KR"
    if (-not $NoShortcut) { Step "shortcut -> $shortcut" }
    Step 'DRY RUN: done, nothing changed'
    return
}

# 1. build (the Korean table is composed for the English text of the installed game version)
if (-not $NoBuild) {
    Step 'building'
    & (Join-Path $root 'build.ps1') -GameDir $GameDir
}
if (-not (Test-Path $builtPak)) { throw "Not built: $builtPak (run build.ps1)" }
if (-not (Test-Path $builtExe)) { throw "Not built: $builtExe (run build.ps1)" }

# 2. the record of how things were before the first install (written BEFORE any change,
#    so an install that stops half-way can still be undone by uninstall.ps1)
New-Item -ItemType Directory -Force (Join-Path $modDir 'Paks') | Out-Null
$statePath = Join-Path $modDir 'install-state.json'
if (-not (Read-State $statePath)) {
    $state = [ordered]@{
        stateVersion = 1
        languageBefore = Get-GameLanguage $settings      # $null: the game was never started
        modListExisted = (Test-Path -LiteralPath $modList)
        shortcut = ''
    }
    if ($state.modListExisted) { Copy-Item -LiteralPath $modList "$modList.mw5kr.bak" -Force }
    Write-Utf8 $statePath ($state | ConvertTo-Json)
}
$state = Read-State $statePath

# 3. the mod
Step "mod -> $modDir"
Copy-Item -LiteralPath $builtPak (Join-Path $modDir "Paks\$ModName.pak") -Force
Copy-Item -LiteralPath (Join-Path $builtMod 'mod.json') (Join-Path $modDir 'mod.json') -Force
$fontNotice = Join-Path $builtMod 'TheJamsil-LICENSE.txt'      # the font's terms of use stay next to the pak that holds the font
if (Test-Path -LiteralPath $fontNotice) { Copy-Item -LiteralPath $fontNotice (Join-Path $modDir 'TheJamsil-LICENSE.txt') -Force }
$version = (Get-Content -LiteralPath (Join-Path $root 'VERSION') -TotalCount 1).Trim()
$commit = ''
if (Test-Path (Join-Path $root '.git')) { try { $commit = (& git -C $root rev-parse --short HEAD 2>$null) } catch { } }
$report = ''
if (Test-Path (Join-Path $root 'build\report.txt')) { $report = [IO.File]::ReadAllText((Join-Path $root 'build\report.txt')) }
Write-Utf8 (Join-Path $modDir 'table-version.txt') ("MW5-KR $version`r`ncommit: $commit`r`ninstalled: $(Get-Date -Format 'yyyy-MM-dd HH:mm')`r`n`r`n$report")

# 4. launcher next to MechWarrior.exe
Step "launcher -> $installedExe"
Copy-Item -LiteralPath $builtExe $installedExe -Force

# 5. Korean on: the launcher itself writes the mod list entry and the language (one implementation)
& $installedExe --set ko-KR | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'The launcher could not set the language and the mod list (MW5KRLauncher.exe --set ko-KR).' }
Step "mod list: $ModName enabled in $modList"
Step "language: LanguageCulture=$(Get-GameLanguage $settings)"

# 6. desktop shortcut
if (-not $NoShortcut) {
    $shell = New-Object -ComObject WScript.Shell
    $s = $shell.CreateShortcut($shortcut)
    $s.TargetPath = $installedExe
    $s.WorkingDirectory = $GameDir
    $s.IconLocation = (Join-Path $GameDir 'MechWarrior.exe') + ',0'
    $s.Description = 'MechWarrior 5 language launcher'
    $s.Save()
    $state.shortcut = $shortcut
    Write-Utf8 $statePath ($state | ConvertTo-Json)
    Step "shortcut -> $shortcut"
}
Step 'done. Start the game with the desktop shortcut.'

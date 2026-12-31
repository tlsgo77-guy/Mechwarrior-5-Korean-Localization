# Removes the Korean mod and the language launcher installed by install.ps1.
#   powershell -ExecutionPolicy Bypass -File .\uninstall.ps1 [-GameDir <folder>] [-DryRun]
# Removes: MW5KRLauncher.exe, MW5Mercs\Mods\MW5KR\, the desktop shortcut, the MW5KR entry in
# MW5Mercs\Mods\modlist.json. The game language goes back to what it was before the install
# (English if it was Korean or unknown: without the mod the game has no Korean).
# Nothing else is touched: saves, other mods, the other settings.
# (ASCII only on purpose: Windows PowerShell 5.1 reads BOM-less scripts as ANSI.)
param(
    [string]$GameDir = 'C:\Program Files (x86)\Steam\steamapps\common\MechWarrior 5 Mercenaries',
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $root 'install-common.ps1')

function Step($text) { Write-Host "[uninstall] $text" }

if (-not (Test-Path (Join-Path $GameDir 'MechWarrior.exe'))) { throw "MechWarrior 5 not found at $GameDir (use -GameDir)" }
if (Get-Process -Name $GameProcess -ErrorAction SilentlyContinue) { throw 'MechWarrior 5 is running. Close the game first.' }
if (Get-Process -Name 'MW5KRLauncher' -ErrorAction SilentlyContinue) { throw 'The language launcher is open. Close it first.' }

$modsDir = Join-Path $GameDir 'MW5Mercs\Mods'
$modDir = Join-Path $modsDir $ModName
$modList = Join-Path $modsDir 'modlist.json'
$installedExe = Join-Path $GameDir $LauncherName
$settings = Get-SettingsPath
$state = Read-State (Join-Path $modDir 'install-state.json')
$shortcut = Join-Path ([Environment]::GetFolderPath('Desktop')) "$ShortcutLabel.lnk"
if ($state -and $state.shortcut) { $shortcut = $state.shortcut }

$language = 'en'
if ($state -and $state.languageBefore -and $state.languageBefore -ne 'ko-KR') { $language = $state.languageBefore }
$now = Get-GameLanguage $settings

if ($DryRun) {
    Step 'DRY RUN: nothing is removed or set'
    foreach ($p in @($installedExe, $modDir, $shortcut, "$modList.mw5kr.bak")) {
        if (Test-Path -LiteralPath $p) { Step "would remove: $p" } else { Step "not there: $p" }
    }
    Step "mod list: the entry $ModName would be removed from $modList"
    if ($null -eq $now) { Step 'language: no LanguageCulture line to change' }
    elseif ($now -eq 'ko-KR') { Step "language: LanguageCulture ko-KR -> $language" }
    else { Step "language: LanguageCulture stays '$now' (it is not Korean)" }
    Step 'DRY RUN: done, nothing changed'
    return
}

if (Remove-ModListEntry $modList $ModName) { Step "mod list: entry $ModName removed" }
# Korean cannot be shown without the mod; any other language the owner chose meanwhile is kept.
if ($now -eq 'ko-KR') {
    if (Set-GameLanguage $settings $language) { Step "language: LanguageCulture ko-KR -> $language" }
}
foreach ($p in @($installedExe, $shortcut, "$modList.mw5kr.bak")) {
    if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force; Step "removed $p" }
}
if (Test-Path -LiteralPath $modDir) { Remove-Item -LiteralPath $modDir -Recurse -Force; Step "removed $modDir" }
Step 'done.'

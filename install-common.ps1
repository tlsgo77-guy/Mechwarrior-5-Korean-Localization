# Shared by install.ps1 and uninstall.ps1 (dot-sourced). ASCII only.
$script:ModName = 'MW5KR'
$script:LauncherName = 'MW5KRLauncher.exe'
$script:GameProcess = 'MechWarrior-Win64-Shipping'
# "MechWarrior 5 <hangugeo> <launcher>"
$script:ShortcutLabel = 'MechWarrior 5 ' + (-join [char[]](0xD55C, 0xAD6D, 0xC5B4)) + ' ' + (-join [char[]](0xB7F0, 0xCC98))
$script:Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$script:Latin1 = [Text.Encoding]::GetEncoding(28591)

function Read-Utf8($path) { [IO.File]::ReadAllText($path, [Text.Encoding]::UTF8) }
function Write-Utf8($path, $text) { [IO.File]::WriteAllText($path, $text, $script:Utf8NoBom) }

function Read-State($path) {
    if (-not (Test-Path -LiteralPath $path)) { return $null }
    try { return (Read-Utf8 $path) | ConvertFrom-Json } catch { return $null }
}

function Get-SettingsPath {
    Join-Path $env:LOCALAPPDATA 'MW5Mercs\Saved\Config\WindowsNoEditor\GameUserSettings.ini'
}

function Get-GameVersion($gameDir) {
    $path = Join-Path $gameDir 'game_info.xml'
    if (-not (Test-Path -LiteralPath $path)) { return '' }
    $m = [regex]::Match([IO.File]::ReadAllText($path), 'Game Version="([^"]+)"')
    if ($m.Success) { return $m.Groups[1].Value }
    return ''
}

# The game writes GameUserSettings.ini as UTF-16 with a byte order mark when it holds non-ASCII
# text, otherwise as plain bytes. Returns the text and the encoding to write it back with.
function Read-Settings($path) {
    $raw = [IO.File]::ReadAllBytes($path)
    if ($raw.Length -ge 2 -and $raw[0] -eq 0xFF -and $raw[1] -eq 0xFE) {
        $enc = New-Object System.Text.UnicodeEncoding($false, $true)
        return @{ Text = $enc.GetString($raw, 2, $raw.Length - 2); Encoding = $enc }
    }
    return @{ Text = $script:Latin1.GetString($raw); Encoding = $script:Latin1 }
}

# LanguageCulture value, or $null when there is no settings file or no such line.
function Get-GameLanguage($path) {
    if (-not $path -or -not (Test-Path -LiteralPath $path)) { return $null }
    $m = [regex]::Match((Read-Settings $path).Text, '(?m)^LanguageCulture=(.*?)\r?$')
    if (-not $m.Success) { return $null }
    return $m.Groups[1].Value.Trim()
}

# Replaces the value of the existing LanguageCulture line. Returns $true if the file was changed.
function Set-GameLanguage($path, $languageId) {
    if (-not (Test-Path -LiteralPath $path)) { return $false }
    $s = Read-Settings $path
    $new = [regex]::Replace($s.Text, '(?m)^LanguageCulture=.*?(\r?)$', ('LanguageCulture=' + $languageId + '${1}'))
    if ($new -eq $s.Text) { return $false }
    $body = $s.Encoding.GetBytes($new)
    $bom = $s.Encoding.GetPreamble()
    [IO.File]::WriteAllBytes($path, [byte[]]($bom + $body))
    return $true
}

# Removes one mod's entry from the game's modlist.json. Returns $true if the file was changed.
function Remove-ModListEntry($path, $modName) {
    if (-not (Test-Path -LiteralPath $path)) { return $false }
    $text = Read-Utf8 $path
    $entry = '"' + [regex]::Escape($modName) + '"\s*:\s*\{[^{}]*\}'
    $new = [regex]::Replace($text, ('\s*' + $entry + '\s*,'), '')
    if ($new -eq $text) { $new = [regex]::Replace($text, (',\s*' + $entry), '') }
    if ($new -eq $text) { $new = [regex]::Replace($text, ('\s*' + $entry + '(\s*)'), "`r`n`t") }
    if ($new -eq $text) { return $false }
    Write-Utf8 $path $new
    return $true
}

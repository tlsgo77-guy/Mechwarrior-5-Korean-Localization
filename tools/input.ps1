# Test helper: a short list of inputs for the game (walking in the ship, holding a key), then nothing else.
#   powershell -File tools\input.ps1 "look 400 0" "hold W 1500" "tap F" "wait 500" "click"
#     look dx dy     relative mouse movement (first-person view)
#     hold KEY ms    key held down for ms
#     tap KEY        key pressed shortly
#     click          left mouse button at the current position
#     wait ms
#   KEY: one letter or digit, or ESC TAB ENTER SPACE SHIFT F1..F12
# Like shot.ps1, every step is sent only while the game window is the foreground window (exit code 3 otherwise).
$ErrorActionPreference = 'Stop'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class NativeIn {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint code, uint mapType);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
    [DllImport("user32.dll")] public static extern void mouse_event(uint flags, int dx, int dy, uint data, UIntPtr extra);
}
'@
$names = @{ ESC = 0x1B; TAB = 0x09; ENTER = 0x0D; SPACE = 0x20; SHIFT = 0x10 }
1..12 | ForEach-Object { $names["F$_"] = 0x6F + $_ }
function Get-Vk($key) {
    $k = $key.ToUpper()
    if ($names.ContainsKey($k)) { return $names[$k] }
    if ($k.Length -eq 1) { return [int][char]$k }
    throw "unknown key $key"
}
function Send-Key($vk, $ms) {
    $scan = [byte][NativeIn]::MapVirtualKey([uint32]$vk, 0)
    # as a scan code (flag 8): the game reads letter keys this way also while a Korean IME is active
    [NativeIn]::keybd_event(0, $scan, 8, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds $ms
    [NativeIn]::keybd_event(0, $scan, 10, [UIntPtr]::Zero)
}
foreach ($step in $args) {
    $game = Get-Process 'MechWarrior-Win64-Shipping' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $game) { Write-Host 'GUARD: game not running; no input sent'; exit 3 }
    if ([NativeIn]::GetForegroundWindow() -ne $game.MainWindowHandle) { Write-Host 'GUARD: game is not the foreground window; no input sent'; exit 3 }
    $p = $step -split '\s+'
    switch ($p[0]) {
        'look' {
            # in small pieces, so that the game sees a movement and not a jump
            $dx = [int]$p[1]; $dy = [int]$p[2]; $n = [Math]::Max(1, [int]([Math]::Max([Math]::Abs($dx), [Math]::Abs($dy)) / 20))
            for ($i = 0; $i -lt $n; $i++) { [NativeIn]::mouse_event(1, [int]($dx / $n), [int]($dy / $n), 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 8 }
        }
        'hold' { Send-Key (Get-Vk $p[1]) ([int]$p[2]) }
        'tap' { Send-Key (Get-Vk $p[1]) 60 }
        'click' { [NativeIn]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 60; [NativeIn]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero) }
        'wait' { Start-Sleep -Milliseconds ([int]$p[1]) }
        default { throw "unknown step $step" }
    }
    Start-Sleep -Milliseconds 120
}

# Test helper: holds one key down in the game for a while (for "hold ESC to skip").
#   powershell -File tools\hold.ps1 -Vk 0x1B [-Ms 2500]
# Like shot.ps1, the key is sent only while the game window is the foreground window (exit code 3 otherwise).
param([Parameter(Mandatory)][int]$Vk, [int]$Ms = 2500)
$ErrorActionPreference = 'Stop'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class NativeKey {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint code, uint mapType);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
}
'@
$game = Get-Process 'MechWarrior-Win64-Shipping' -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $game) { Write-Host 'GUARD: game not running; no input sent'; exit 3 }
if ([NativeKey]::GetForegroundWindow() -ne $game.MainWindowHandle) { Write-Host 'GUARD: game is not the foreground window; no input sent'; exit 3 }
$scan = [byte][NativeKey]::MapVirtualKey([uint32]$Vk, 0)
[NativeKey]::keybd_event([byte]$Vk, $scan, 0, [UIntPtr]::Zero)
Start-Sleep -Milliseconds $Ms
[NativeKey]::keybd_event([byte]$Vk, $scan, 2, [UIntPtr]::Zero)

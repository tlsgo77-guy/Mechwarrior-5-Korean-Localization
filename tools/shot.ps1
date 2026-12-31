# Test helper: screenshot of the primary screen, optionally a key or a click sent to the game first.
#   powershell -File tools\shot.ps1 -Out work\shots\menu.jpg [-Scale 0.5] [-Keys "{ESC}"] [-X n -Y n] [-Wait 2]
# Keys and clicks are sent only while the game window is the foreground window; the focus is never
# taken from another window (if somebody is using the PC, nothing is sent and the exit code is 3).
param(
    [Parameter(Mandatory)][string]$Out, [double]$Scale = 0.5,
    [string]$Keys = '', [int]$X = -1, [int]$Y = -1, [double]$Wait = 1.5
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class Native {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extra);
}
'@
[Native]::SetProcessDPIAware() | Out-Null

if ($Keys -or $X -ge 0) {
    $game = Get-Process 'MechWarrior-Win64-Shipping' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $game) { Write-Host 'GUARD: game not running; no input sent'; exit 3 }
    if ([Native]::GetForegroundWindow() -ne $game.MainWindowHandle) { Write-Host 'GUARD: game is not the foreground window; no input sent'; exit 3 }
    if ($X -ge 0) {
        [Native]::SetCursorPos($X, $Y) | Out-Null
        Start-Sleep -Milliseconds 150
        [Native]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 60
        [Native]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
    }
    if ($Keys) { [System.Windows.Forms.SendKeys]::SendWait($Keys) }
    Start-Sleep -Milliseconds ([int]($Wait * 1000))
}

$dir = Split-Path -Parent $Out
if ($dir) { New-Item -ItemType Directory -Force $dir | Out-Null }
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$full = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($full)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); $g.Dispose()
$small = New-Object System.Drawing.Bitmap $full, ([int]($b.Width * $Scale)), ([int]($b.Height * $Scale))
$small.Save($Out, [System.Drawing.Imaging.ImageFormat]::Jpeg)
$small.Dispose(); $full.Dispose()
Write-Host "screen $($b.Width)x$($b.Height) -> $Out"

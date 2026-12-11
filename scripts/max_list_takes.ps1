# SPDX-License-Identifier: GPL-3.0-or-later
<#
.SYNOPSIS
    Reads the "Animation Take" list that 3ds Max shows for an FBX file.

.DESCRIPTION
    The 3ds Max FBX plug-in does not expose the takes of a file to scripts, so this
    starts 3ds Max, lets it open its normal FBX import dialog for the file, reads the
    items of the Animation Take list from that dialog, saves a picture of the dialog
    with the list open, and closes the 3ds Max it started. Nothing is imported.

    3ds Max appears on screen while this runs. Leave the mouse and keyboard alone
    until it has finished (about one minute).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\max_list_takes.ps1 `
        -Fbx "Q:\Demo\Merged\Character_All_Animations.fbx" -OutDir "Q:\Demo\Merged"
#>
param(
    [Parameter(Mandatory = $true)][string]$Fbx,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string]$Max = "C:\Program Files\Autodesk\3ds Max 2027\3dsmax.exe",
    [int]$TimeoutSeconds = 240
)

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices;
public class GcaioWin32 {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, StringBuilder l);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, int msg, IntPtr w, IntPtr l);
}
"@

$CB_GETCOUNT = 0x146; $CB_GETCURSEL = 0x147; $CB_GETLBTEXT = 0x148; $CB_SHOWDROPDOWN = 0x14F
$automation = [System.Windows.Automation.AutomationElement]
$scope = [System.Windows.Automation.TreeScope]
$anything = [System.Windows.Automation.Condition]::TrueCondition

$script = Join-Path $env:TEMP "gcaio_max_import.ms"
# The dialog is cancelled below, after which 3ds Max quits by itself.
@("importFile @`"$Fbx`" using:FBXIMP", "quitMax #noPrompt") | Set-Content -Encoding ascii $script
$process = Start-Process -FilePath $Max -ArgumentList @("-U", "MAXScript", "`"$script`"") -PassThru

function Find-ImportDialog {
    $own = New-Object System.Windows.Automation.PropertyCondition($automation::ProcessIdProperty, $process.Id)
    foreach ($window in $automation::RootElement.FindAll($scope::Children, $own)) {
        if ($window.Current.Name -like "*FBX Import*") { return $window }
        foreach ($child in $window.FindAll($scope::Children, $anything)) {
            if ($child.Current.Name -like "*FBX Import*") { return $child }
        }
    }
    return $null
}

try {
    $dialog = $null
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while (-not $dialog -and (Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 3
        $dialog = Find-ImportDialog
    }
    if (-not $dialog) {
        $own = New-Object System.Windows.Automation.PropertyCondition($automation::ProcessIdProperty, $process.Id)
        $seen = $automation::RootElement.FindAll($scope::Children, $own) | ForEach-Object { "'" + $_.Current.Name + "'" }
        throw "The FBX import dialog did not appear within $TimeoutSeconds seconds. 3ds Max windows open: $($seen -join ', '). Close any start-up prompt in 3ds Max and run again."
    }
    Start-Sleep -Seconds 2

    $controls = $dialog.FindAll($scope::Descendants, $anything)
    $label = $controls | Where-Object { $_.Current.Name -eq "Animation Take:" } | Select-Object -First 1
    if (-not $label) { throw "The dialog has no 'Animation Take' field. Is Animation ticked?" }
    $combo = $controls | Where-Object {
        $_.Current.ClassName -eq "ComboBox" -and
        [math]::Abs($_.Current.BoundingRectangle.Y - $label.Current.BoundingRectangle.Y) -lt 4
    } | Select-Object -First 1
    if (-not $combo) { throw "The Animation Take list was not found." }

    $handle = [IntPtr]$combo.Current.NativeWindowHandle
    $count = [GcaioWin32]::SendMessage($handle, $CB_GETCOUNT, [IntPtr]::Zero, [IntPtr]::Zero).ToInt32()
    $names = for ($index = 0; $index -lt $count; $index++) {
        $text = New-Object System.Text.StringBuilder 512
        [void][GcaioWin32]::SendMessage($handle, $CB_GETLBTEXT, [IntPtr]$index, $text)
        $text.ToString()
    }
    $selected = [GcaioWin32]::SendMessage($handle, $CB_GETCURSEL, [IntPtr]::Zero, [IntPtr]::Zero).ToInt32()

    "dialog: $($dialog.Current.Name)"
    for ($index = 0; $index -lt $count; $index++) { "take[$index]=$($names[$index])" }
    "selected: $($names[$selected])"
    $names | Set-Content -Encoding utf8 (Join-Path $OutDir "max_take_list.txt")

    # Picture of the dialog with the list open.
    [void][GcaioWin32]::SetForegroundWindow([IntPtr]$dialog.Current.NativeWindowHandle)
    Start-Sleep -Milliseconds 600
    [void][GcaioWin32]::SendMessage($handle, $CB_SHOWDROPDOWN, [IntPtr]1, [IntPtr]::Zero)
    Start-Sleep -Milliseconds 900
    $bounds = $dialog.Current.BoundingRectangle
    $bitmap = New-Object System.Drawing.Bitmap ([int]$bounds.Width), ([int]$bounds.Height)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.CopyFromScreen([int]$bounds.X, [int]$bounds.Y, 0, 0, $bitmap.Size)
    $bitmap.Save((Join-Path $OutDir "max_take_list.png"), [System.Drawing.Imaging.ImageFormat]::Png)
    $graphics.Dispose(); $bitmap.Dispose()
    [void][GcaioWin32]::SendMessage($handle, $CB_SHOWDROPDOWN, [IntPtr]::Zero, [IntPtr]::Zero)
}
finally {
    # Cancel the dialog so nothing is imported; the start-up script then quits 3ds Max.
    if ($dialog) {
        [void][GcaioWin32]::PostMessage([IntPtr]$dialog.Current.NativeWindowHandle, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)  # WM_CLOSE
        [void]$process.WaitForExit(60000)
    }
    # Fallback: close only the 3ds Max this script started.
    if (-not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
    Remove-Item $script -ErrorAction SilentlyContinue
}

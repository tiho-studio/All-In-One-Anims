# SPDX-License-Identifier: GPL-3.0-or-later
<#
.SYNOPSIS
    Reads the "Animation Take" list that 3ds Max shows for an FBX file.

.DESCRIPTION
    The 3ds Max FBX plug-in does not expose the takes of a file to scripts, so this
    starts 3ds Max, lets it open its normal FBX import dialog for the file, reads the
    items of the Animation Take list from that dialog, saves a picture of the dialog
    with the list open, and closes the 3ds Max it started. Nothing is imported.

    With -Take, it instead chooses that take in the dialog, clicks OK so 3ds Max
    imports the file with that take, moves the time slider into the take and saves
    a picture of the viewport (max_take_<name>.png) and the imported frame range
    (max_take_<name>.txt) before 3ds Max quits. The viewport shows the materials
    with their texture maps. With -SequenceEnd it also saves one picture every
    -SequenceStep frames from frame 0 to that frame (max_seq_<name>_<frame>.png),
    for an animated picture of the take.

    3ds Max appears on screen while this runs. Leave the mouse and keyboard alone
    until it has finished (about one minute).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\max_list_takes.ps1 `
        -Fbx "Q:\Demo\Merged\Character_All_Animations.fbx" -OutDir "Q:\Demo\Merged"

    powershell -ExecutionPolicy Bypass -File scripts\max_list_takes.ps1 `
        -Fbx "Q:\Mixamo\Merged\David_All_Animations.fbx" -OutDir "Q:\Mixamo\Merged" -Take "Mma Kick"
#>
param(
    [Parameter(Mandatory = $true)][string]$Fbx,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string]$Max = "C:\Program Files\Autodesk\3ds Max 2027\3dsmax.exe",
    [string]$Take = "",
    [int]$Frame = -1,
    [int]$SequenceEnd = -1,
    [int]$SequenceStep = 2,
    [string[]]$Probe = @("Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot"),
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
  [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr h);
  [DllImport("user32.dll")] public static extern int GetDlgCtrlID(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [StructLayout(LayoutKind.Sequential)] public struct COMBOBOXINFO {
    public int cbSize; public RECT rcItem; public RECT rcButton; public int stateButton;
    public IntPtr hwndCombo; public IntPtr hwndItem; public IntPtr hwndList; }
  [DllImport("user32.dll")] public static extern bool GetComboBoxInfo(IntPtr h, ref COMBOBOXINFO i);
}
"@

$CB_GETCOUNT = 0x146; $CB_GETCURSEL = 0x147; $CB_GETLBTEXT = 0x148; $CB_SETCURSEL = 0x14E; $CB_SHOWDROPDOWN = 0x14F
$automation = [System.Windows.Automation.AutomationElement]
$scope = [System.Windows.Automation.TreeScope]
$anything = [System.Windows.Automation.Condition]::TrueCondition

$script = Join-Path $env:TEMP "gcaio_max_import.ms"
$lines = @()
if ($Take) {
    # Import as new objects ("Add") so the character appears in the empty scene.
    # Note: the FBX plug-in remembers this as its last-used setting.
    $lines += 'FBXImporterSetParam "Mode" #create'
}
$lines += "importFile @`"$Fbx`" using:FBXIMP"
if ($Take) {
    # Runs after the dialog was confirmed with the chosen take.
    $safe = ($Take -replace '[^A-Za-z0-9_-]', '_')
    $picture = Join-Path $OutDir "max_take_$safe.png"
    $info = Join-Path $OutDir "max_take_$safe.txt"
    $probeList = ($Probe | ForEach-Object { "`"$_`"" }) -join ","
    $lines += @(
        # Heights of a few bones on every frame, to compare with the source clip.
        "gcaioInfo = createFile @`"$info`"",
        "format `"range=% objects=%\n`" animationRange objects.count to:gcaioInfo",
        "format `"names=%\n`" (for o in objects collect o.name) to:gcaioInfo",
        "for n in #($probeList) do (o = (for x in objects where matchPattern x.name pattern:(`"*`" + n) collect x)[1]; if o != undefined do (format `"% %`" n o.name to:gcaioInfo; for t = 0 to 120 do (p = at time t o.transform.pos; format `" %,%,%`" p.x p.y p.z to:gcaioInfo); format `"\n`" to:gcaioInfo))",
        "close gcaioInfo",
        "clearSelection()",
        "hideByCategory.helpers = true",
        "hideByCategory.bones = true",
        "viewport.setLayout #layout_1",
        "viewport.setType #view_front",
        "viewport.setType #view_persp_user",
        "viewport.SetRenderLevel #smoothhighlights",
        "viewport.setShowEdgeFaces false",
        # Show the imported materials with their texture maps.
        "for o in geometry where o.material != undefined do (ms = if classof o.material == Multimaterial then o.material.materialList else #(o.material); for m in ms where m != undefined do try (showTextureMap m true) catch ())",
        "try (vs = NitrousGraphicsManager.GetActiveViewportSetting(); vs.VisualStyleMode = #Realistic) catch ()",
        "try (viewport.setGridVisibility (viewport.activeViewport) false) catch ()",
        "max zoomext sel all",
        $(if ($Frame -ge 0) { "sliderTime = $Frame" } else { "sliderTime = (animationRange.start + animationRange.end) / 2" }),
        "max views redraw",
        "gcaioDib = gw.getViewportDib()",
        "gcaioDib.filename = @`"$picture`"",
        "save gcaioDib"
    )
    if ($SequenceEnd -ge 0) {
        $prefix = Join-Path $OutDir "max_seq_$($safe)_"
        $lines += "for f = 0 to $SequenceEnd by $SequenceStep do (sliderTime = f; max views redraw; d = gw.getViewportDib(); d.filename = @`"$prefix`" + (formattedPrint f format:`"03d`") + `".png`"; save d)"
    }
}
$lines += "quitMax #noPrompt"
$lines | Set-Content -Encoding ascii $script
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

    # Picture of the dialog with the list open. Each window draws itself into the
    # picture (PrintWindow), so other windows on the screen cannot get into it.
    [void][GcaioWin32]::SetForegroundWindow([IntPtr]$dialog.Current.NativeWindowHandle)
    Start-Sleep -Milliseconds 600
    [void][GcaioWin32]::SendMessage($handle, $CB_SHOWDROPDOWN, [IntPtr]1, [IntPtr]::Zero)
    Start-Sleep -Milliseconds 900
    $dialogHandle = [IntPtr]$dialog.Current.NativeWindowHandle
    $info = New-Object GcaioWin32+COMBOBOXINFO
    $info.cbSize = [System.Runtime.InteropServices.Marshal]::SizeOf($info)
    [void][GcaioWin32]::GetComboBoxInfo($handle, [ref]$info)
    $dialogRect = New-Object GcaioWin32+RECT; [void][GcaioWin32]::GetWindowRect($dialogHandle, [ref]$dialogRect)
    $listRect = New-Object GcaioWin32+RECT; [void][GcaioWin32]::GetWindowRect($info.hwndList, [ref]$listRect)
    $width = [math]::Max($dialogRect.Right, $listRect.Right) - $dialogRect.Left
    $height = [math]::Max($dialogRect.Bottom, $listRect.Bottom) - $dialogRect.Top
    $bitmap = New-Object System.Drawing.Bitmap $width, $height
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.Clear([System.Drawing.Color]::White)
    foreach ($part in @(@($dialogHandle, $dialogRect), @($info.hwndList, $listRect))) {
        $rect = $part[1]
        $piece = New-Object System.Drawing.Bitmap ($rect.Right - $rect.Left), ($rect.Bottom - $rect.Top)
        $pieceGraphics = [System.Drawing.Graphics]::FromImage($piece)
        $hdc = $pieceGraphics.GetHdc()
        [void][GcaioWin32]::PrintWindow($part[0], $hdc, 2)
        $pieceGraphics.ReleaseHdc($hdc); $pieceGraphics.Dispose()
        $graphics.DrawImage($piece, $rect.Left - $dialogRect.Left, $rect.Top - $dialogRect.Top)
        $piece.Dispose()
    }
    $bitmap.Save((Join-Path $OutDir "max_take_list.png"), [System.Drawing.Imaging.ImageFormat]::Png)
    $graphics.Dispose(); $bitmap.Dispose()
    [void][GcaioWin32]::SendMessage($handle, $CB_SHOWDROPDOWN, [IntPtr]::Zero, [IntPtr]::Zero)

    if ($Take) {
        $index = [array]::IndexOf([string[]]$names, $Take)
        if ($index -lt 0) { throw "The take '$Take' is not in the list." }
        [void][GcaioWin32]::SendMessage($handle, $CB_SETCURSEL, [IntPtr]$index, [IntPtr]::Zero)
        # Tell the dialog the selection changed (CBN_SELCHANGE), as a click would.
        $parent = [GcaioWin32]::GetParent($handle)
        $id = [GcaioWin32]::GetDlgCtrlID($handle)
        [void][GcaioWin32]::SendMessage($parent, 0x0111, [IntPtr](($id -band 0xFFFF) -bor (1 -shl 16)), $handle)
        Start-Sleep -Milliseconds 600
        "chosen: $Take"
        $ok = $controls | Where-Object { $_.Current.Name -eq "OK" -and $_.Current.ClassName -eq "Button" } | Select-Object -First 1
        if (-not $ok) { throw "The OK button was not found." }
        # BM_CLICK, posted: returns at once, while the dialog closes and the import runs.
        [void][GcaioWin32]::PostMessage([IntPtr]$ok.Current.NativeWindowHandle, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)
        $dialog = $null   # confirmed: 3ds Max imports, runs the rest of the script and quits
        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) { throw "3ds Max did not finish the import in time." }
        if (Test-Path $info) { Get-Content $info }
    }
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

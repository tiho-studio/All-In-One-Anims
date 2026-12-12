# Full tutorial

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/).

This tutorial goes from exported files to a merged FBX checked in 3ds Max. You do not need to know Blender. Every screenshot is a real capture of version 2.1.0 in Blender 5.3 and 3ds Max 2027. Most use a small box character that the test scripts generate, because it also shows the error cases; for a real character, see the [Mixamo tutorial](MIXAMO_TUTORIAL.md).

Contents: [1. Prepare your files](#1-prepare-your-files) · [2. Open the panel](#2-open-the-panel) · [3. Choose the character](#3-choose-the-character) · [4. Add the animations](#4-add-the-animations) · [5. Choose the output](#5-choose-the-output) · [6. Check the files](#6-check-the-files-optional) · [7. Merge and export](#7-merge-and-export) · [8. Review in Blender](#8-review-the-takes-in-blender) · [9. Check in 3ds Max](#9-check-the-file-in-3ds-max) · [10. When files are skipped](#10-when-files-are-skipped) · [11. Advanced settings](#11-advanced-settings)

## 1. Prepare your files

**The character.** Export your character from Character Creator or AccuRig as an FBX that contains the mesh, the skin weights and the skeleton, standing in T-pose. Keep this file. The add-on only reads it.

**The animations.** From Cascadeur (or any other tool), export each animation to its own FBX, using the same skeleton as the character. A mesh is not needed in these files.

- **One animation per file.** A file that holds several takes is skipped, because only one take can be named after the file.
- **The file name becomes the take name.** `Sailor_Attack_UpSwing.fbx` gives the take `Sailor_Attack_UpSwing`. Rename files before merging rather than takes afterwards.
- **Binary FBX.** Text (ASCII) FBX cannot be read by Blender's importer.
- **Same units as the character.** If the character was exported in centimetres, export the animations in centimetres too.
- **Any frame rate.** The first usable clip sets the frame rate of the merged file. Clips with another frame rate are resampled and keep their length in seconds.

A layout like this works well:

```text
MyCharacter/
    Character_Tpose.fbx
    Animations/
        Idle.fbx
        Jump.fbx
        Run_InPlace.fbx
        Walk_RootMotion.fbx
```

## 2. Open the panel

1. Start Blender. You can leave the default scene as it is; the add-on does not touch it.
2. Move the mouse over the 3D Viewport and press **N**. A sidebar opens on the right.
3. Click the **All in One FBX Character** tab on the edge of the sidebar.

![The 3D Viewport sidebar with the All in One FBX Character tab open](screenshots/04_sidebar_panel.png)

*The panel. The **tiho.studio** button at the top opens https://tiho.studio/ in your browser when you click it. Nothing opens by itself.*

Tip: drag the left edge of the sidebar to make it wider. Long messages wrap to the width you give it.

## 3. Choose the character

Under **1. Character**, click the folder icon at the right of the field and choose your T-pose FBX. You can also paste a path into the field.

The **3. Output** field fills in automatically with a name next to the character (`Character_Tpose_All_Animations.fbx`). You can change it in step 5.

## 4. Add the animations

There are three ways. Use whichever suits you; you can mix them.

**Select files (the + button).** Click **+** next to the list. In the file browser, click the first file, Shift-click the last (or Ctrl-click to pick individual files), then click **Add Animation Files**.

![File browser with four animation files selected](screenshots/05_select_animation_files.png)

*Four files selected at once.*

**Add a whole folder (the folder button).** Click the folder button under **+**, go into the folder that holds the animations and click **Add This Folder**. Every `.fbx` in that folder is added, in alphabetical order. Sub-folders are not searched, and the character file is left out if it is in the same folder.

![File browser opened by the folder button, inside the Animations folder](screenshots/07_add_folder.png)

*Adding every FBX of a folder.*

**Type a path.** Open the **⌄** menu next to the list and choose **Add Empty Row (Type a Path)**, then type or paste the path into the field under the list.

The list controls:

| Control | What it does |
|---|---|
| **+** | Browse for one or more animation files. |
| Folder | Add every FBX in a folder. |
| **−** | Remove the selected row. The file on disk is not deleted. |
| **⌄** | More tools: add an empty row, remove rows whose file is missing, clear the list. |
| Field under the list | The path of the selected row. You can edit it. |

A file can only be in the list once. Adding it again does nothing. A row whose file cannot be found is marked **(missing)**.

## 5. Choose the output

Under **3. Output**, click the folder icon and choose a folder and file name, or edit the suggested one. The name must end in `.fbx` and must not be one of your input files.

![The panel with the character, four animations and the output path filled in](screenshots/06_inputs_and_output.png)

*Everything filled in and ready.*

## 6. Check the files (optional)

Click **Check Files**. Nothing is imported or written. The add-on reads the files and lists, for each animation, its length, frame rate and the take name it will get. Problems that can be seen from the files alone are reported here.

![The Results panel after Check Files, listing each clip with length, frame rate and take name](screenshots/08_check_files.png)

*Check Files: four clips ready. Whether each skeleton matches the character is checked during the merge itself.*

## 7. Merge and export

Click **Merge and Export FBX**. Blender is busy for a moment; with many or long clips this can take a while.

If the output file already exists, Blender asks first. Click **Replace** to continue or **Cancel** to keep the existing file.

![Blender asking whether to replace the existing output file](screenshots/12_confirm_overwrite.png)

*An existing file is only replaced after you confirm.*

When it finishes, read **Results**:

![The Results panel listing four exported takes](screenshots/09_export_result.png)

*`Exported 4 take(s), skipped 0.` Each take is listed with its length. The last check mark lines confirm that the written file was read back and verified.*

What the icons mean:

| Icon | Meaning |
|---|---|
| Check mark | Done and correct. |
| Dot | Information. |
| Triangle | A warning. Something was skipped or adjusted; the export still happened. |
| Cross | An error. No file was written. |

**Copy Report** puts the full text on the clipboard, which is handy when asking for help. **Open Folder** opens the folder that holds the merged file.

Your output file is only replaced once the new file has passed verification. If anything fails, the previous file is still there, untouched.

## 8. Review the takes in Blender

After a successful export Blender shows a scene named **All in One Result** with the merged character. Your own scene still exists, unchanged. Click **Back to My Scene** in the panel to return to it.

To see the takes, open the **Animation** workspace (the tab at the top of the window) and switch the bottom editor to **Nonlinear Animation**:

![The NLA editor with one track holding four named strips, and the character posed mid-walk](screenshots/10_review_nla_takes.png)

*One track, **All Imported Animations**, with one strip per take. Press Space to play them one after another.*

The clips sit one after another on the timeline with a small gap, so you can play through them. That layout is only for review. In the FBX each take starts at zero and has its own length.

The review scene is replaced the next time you export. If you do not want it, turn off **Keep Result for Review** in **Advanced Settings**.

## 9. Check the file in 3ds Max

1. In 3ds Max choose **File > Import > Import** and select the merged FBX.
2. In the FBX import dialog, make sure **Animation** is ticked and open **Extra Options**.
3. Open the **Animation Take** list.

![The 3ds Max FBX import dialog with the Animation Take list open](screenshots/14_3ds_max_animation_take_list.png)

*3ds Max 2027, FBX plug-in 2020.3.9: Idle, Jump, Run_InPlace and Walk_RootMotion. "No animation" is the dialog's own entry.*

4. Choose the take you want and click **OK**.

   ![A Mixamo character in 3ds Max on a frame of the imported Mma Kick take](screenshots/mixamo/08_3ds_max_mma_kick.png)

   *An imported take in 3ds Max 2027, from the [Mixamo tutorial](MIXAMO_TUTORIAL.md).*

   3ds Max imports one take per import. To bring in another take onto the same character, import again with **File content** set to **Add and update animation** and choose the next take.

Do not judge the file by Windows 3D Viewer. Its animation menu shows the viewer's own effects, not the takes in your FBX.

## 10. When files are skipped

If a file cannot be used it is left out and the reason is shown. The other files are still merged.

![The Results panel listing six skipped files, each with its reason](screenshots/11_skipped_files_report.png)

*One clip exported, six skipped: a file with no animation, a file with two takes, a different skeleton, a text-format FBX, a missing file and a file exported at another scale.*

Fix the cause and export again, or remove the row. If no file at all can be used, nothing is written and **Results** shows an error. Each message is explained in [Troubleshooting](TROUBLESHOOTING.md).

## 11. Advanced settings

Click **Advanced Settings** in the panel to open it. The defaults suit most characters.

![The Advanced Settings section of the panel](screenshots/13_advanced_settings.png)

*Advanced Settings, with the defaults.*

| Setting | Default | What it does |
|---|---|---|
| Skip Incompatible Clips | On | Leaves out a clip whose skeleton does not match the character. Turn it off to merge such a clip anyway; you get a warning and the motion may be wrong. |
| Clips with a different frame rate | Resample | **Resample** keeps the clip's length in seconds. **Skip** leaves the clip out. |
| Key All Bones | On | Writes keys for every bone in every take, including bones that do not move. Recommended for 3ds Max and game engines. |
| Add Leaf Bones | Off | Adds an extra end bone to each chain. Leave off for game characters. |
| Keep Result for Review | On | Keeps the merged character in the **All in One Result** scene. |
| Preview Gap | 8 | Empty frames between clips on the review timeline. It does not change the exported takes. |

There is one export mode: one take per clip. There is no switch that could produce duplicate takes.

More detail on every control and rule is in the [user manual](USER_MANUAL.md).

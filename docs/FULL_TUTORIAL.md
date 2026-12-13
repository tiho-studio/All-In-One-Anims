# Full tutorial

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/).

This tutorial follows one real example from start to finish. We take the Mixamo character **David** and ten Mixamo animations, merge them in Blender into one FBX with ten named takes, and open that file in 3ds Max. You do not need to know Blender.

![David playing all ten takes of the merged file](media/all_takes.gif)

*The merged file: one character, ten takes, each named after its animation file. Rendered in Blender from the file the add-on wrote.*

Every picture on this page is a real capture of version 2.1.1 in Blender 5.3 and 3ds Max 2027.

Contents: [1. Get the files](#1-get-the-files) · [2. Put them in one place](#2-put-them-in-one-place) · [3. Open the panel](#3-open-the-panel) · [4. Choose the character](#4-choose-the-character) · [5. Add the animations](#5-add-the-animations) · [6. Choose the output](#6-choose-the-output) · [7. Check the files](#7-check-the-files) · [8. Merge and export](#8-merge-and-export) · [9. Look at the takes in Blender](#9-look-at-the-takes-in-blender) · [10. Open the file in 3ds Max](#10-open-the-file-in-3ds-max) · [11. When files are skipped](#11-when-files-are-skipped) · [12. Advanced settings](#12-advanced-settings) · [What was measured](#what-was-measured)

## 1. Get the files

You need one character and its animations:

- **The character:** one FBX with the mesh, the skin weights and the skeleton, in T-pose.
- **The animations:** one FBX per animation, made for the same skeleton. They do not need the mesh.

### From Mixamo

[Mixamo](https://www.mixamo.com/) is a free Adobe service with ready-made characters and animations. You need an Adobe account.

**The character.** Pick a character on the **Characters** tab. Without choosing an animation, click **Download** and choose **FBX Binary (.fbx)** and **T-pose**. Mixamo names the file after its internal name for the character; for David it was `Ch28_nonPBR.fbx`. We renamed it `David_Tpose.fbx`. The name of the character file does not matter.

**The animations.** On the **Animations** tab, with the same character selected, click an animation, then **Download**:

![Mixamo's download settings: FBX Binary, Without Skin, 30 frames per second, no keyframe reduction](screenshots/05_mixamo_download_settings.png)

| Setting | Value | Why |
|---|---|---|
| Format | FBX Binary (.fbx) | Blender reads only binary FBX. |
| Skin | **Without Skin** | The character file already has the mesh, and the files stay small. |
| Frames per Second | 30 | Use one rate for every clip. Other rates work too; the add-on resamples them. |
| Keyframe Reduction | none | Keeps every frame exactly as Mixamo made it. |

We downloaded ten: Breathing Idle, Dying, Hip Hop Dancing, Jump, Mma Kick, Punching, Reaction, Running, Walking and Waving. Walking and Running were downloaded without Mixamo's **In Place** option, so they travel forward; the add-on keeps that motion. Tick **In Place** if your game moves the character itself.

### From other tools

The same rules apply to Character Creator, AccuRig, Cascadeur or any other tool:

- **One animation per file.** A file with several takes is skipped, because only one take can be named after the file.
- **The file name becomes the take name.** `Mma Kick.fbx` gives the take `Mma Kick`. Rename the files before merging.
- **Binary FBX.** Blender cannot read text (ASCII) FBX.
- **Same skeleton and units as the character.** The add-on merges; it does not retarget.
- **Any frame rate.** The first usable clip sets the frame rate of the merged file. Others are resampled and keep their length in seconds.

## 2. Put them in one place

```text
Mixamo/
    David_Tpose.fbx
    Animations/
        Breathing Idle.fbx
        Dying.fbx
        Hip Hop Dancing.fbx
        ... (ten files)
    Merged/            (empty; the result goes here)
```

Spaces in file names are fine.

## 3. Open the panel

1. Start Blender. Your scene stays as it is; the add-on does not change it. (Not installed yet? See [Quick setup](QUICK_SETUP.md).)
2. Move the mouse over the 3D Viewport and press **N**. A sidebar opens on the right.
3. Click the **All in One FBX Character** tab on the edge of the sidebar.

![The empty panel in the sidebar of the 3D Viewport](screenshots/04_sidebar_panel.png)

*The panel. The **tiho.studio** button opens https://tiho.studio/ in your browser when you click it. Nothing opens by itself.*

Tip: drag the left edge of the sidebar to make it wider. Long messages wrap to the width you give it.

## 4. Choose the character

Under **1. Character**, click the folder icon and choose `David_Tpose.fbx`. You can also paste a path into the field.

The **3. Output** field fills in by itself with a name next to the character, here `David_Tpose_All_Animations.fbx`. You can change it in step 6.

## 5. Add the animations

**Select files (the + button).** Click **+** next to the list, go into `Animations`, press **A** to select every file (or click the first and Shift-click the last), and click **Add Animation Files**.

![Blender's file browser with the ten Mixamo animation files selected](screenshots/06_select_animation_files.png)

*Ten files selected at once.*

**Add a whole folder (the folder button).** Click the folder button under **+**, go into the folder and click **Add This Folder**. Every `.fbx` in that folder is added in alphabetical order. Sub-folders are not searched, and the character file is left out if it is in the same folder.

![The file browser opened by the folder button, inside the Animations folder](screenshots/07_add_folder.png)

**Type a path.** Open the **⌄** menu next to the list, choose **Add Empty Row (Type a Path)**, and type or paste the path into the field under the list.

| Control | What it does |
|---|---|
| **+** | Browse for one or more animation files. |
| Folder | Add every FBX in a folder. |
| **−** | Remove the selected row. The file on disk is not deleted. |
| **⌄** | More: add an empty row, remove rows whose file is missing, clear the list. |
| Field under the list | The path of the selected row. You can edit it. |

A file can be in the list only once. A row whose file cannot be found is marked **(missing)**.

## 6. Choose the output

Under **3. Output**, click the folder icon and choose a folder and file name, or edit the suggested one. We chose `Merged/David_All_Animations.fbx`. The name must end in `.fbx` and must not be one of the input files.

![The panel with David, ten animations and the output file filled in](screenshots/08_panel_ready.png)

*Ready: one character, ten animations, one output file.*

## 7. Check the files

Click **Check Files** (optional). Nothing is imported or written. For each animation the add-on lists its length, frame rate and the take name it will get, and reports problems that show in the files alone.

![Results of Check Files: ten files ready, each with length, frame rate and take name](screenshots/09_check_files.png)

*Ten files ready. Whether each skeleton matches the character is checked during the merge.*

## 8. Merge and export

Click **Merge and Export FBX**. With David and ten clips it took about five seconds.

![David mid-kick in Blender after the merge, with the Results panel](screenshots/10_merged_result.png)

*`Exported 10 take(s), skipped 0.` Blender now shows the merged character in a scene named **All in One Result**. Your own scene is unchanged; **Back to My Scene** returns to it.*

If the output file already exists, Blender asks first:

![Blender asking whether to replace the existing output file](screenshots/13_confirm_overwrite.png)

*An existing file is replaced only after you click **Replace**, and only once the new file has passed verification.*

The report, shortened where a line repeats for every clip (**Copy Report** gives the full text):

```text
Character: David_Tpose.fbx - 65 bones, 6 skinned mesh(es).
Imported character: armature 'Armature' (65 bones), 6 skinned mesh(es), 7 object(s).
Output frame rate: 30 FPS (from Breathing Idle.fbx).
Breathing Idle.fbx: saved in a different rest pose (65 bone(s)); the motion was rebuilt on the character's rest pose.
Take 'Breathing Idle': 298 frames, 9.93 s.
Take 'Dying': 132 frames, 4.40 s.
Take 'Hip Hop Dancing': 190 frames, 6.33 s.
Take 'Jump': 28 frames, 0.93 s.
Take 'Mma Kick': 48 frames, 1.60 s.
Take 'Punching': 30 frames, 1.00 s.
Take 'Reaction': 55 frames, 1.83 s.
Take 'Running': 19 frames, 0.63 s.
Take 'Walking': 31 frames, 1.03 s.
Take 'Waving': 16 frames, 0.53 s.
Verified the written file: 10 take(s), 65 bones, 6 skinned mesh(es), 30 FPS.
Saved: ...\Mixamo\Merged\David_All_Animations.fbx
```

**Why every clip says "rebuilt".** A Mixamo animation downloaded *Without Skin* stores its skeleton in the first pose of the animation, not in the T-pose. The add-on notices that and rebuilds each clip from the position of every bone on every frame, so the motion stays exactly as in the file. This is normal for Mixamo; you do not need to do anything. The frame counts are lengths: keys on frames 1 to 49 make a clip 48 frames long.

What the icons mean:

| Icon | Meaning |
|---|---|
| Check mark | Done and correct. |
| Dot | Information. |
| Triangle | A warning. Something was skipped or adjusted; the export still happened. |
| Cross | An error. No file was written. |

**Copy Report** puts the full text on the clipboard. **Open Folder** opens the folder of the merged file.

The merged file contains David's textures, so it opens with them in other programs on any computer.

## 9. Look at the takes in Blender

Open the **Animation** workspace (the tab at the top of the window) and switch the bottom editor to **Nonlinear Animation**. Each take is one strip, named after its file:

![The NLA editor with one strip per take, and David mid-dance](screenshots/11_review_nla_takes.png)

*Ten strips on one track. Press Space to play them one after another.*

The clips sit one after another with a small gap so you can play through them. That layout is only for review: in the FBX each take starts at zero and has its own length.

The review scene is replaced the next time you export. To skip it, turn off **Keep Result for Review** in **Advanced Settings**.

## 10. Open the file in 3ds Max

1. **File > Import > Import** and choose `David_All_Animations.fbx`.
2. In the FBX import dialog, set **File content** to **Add** for an empty scene, make sure **Animation** is ticked, and open **Extra Options > Animation Take**. All ten takes are listed by name:

   ![The 3ds Max FBX import dialog with the ten takes in the Animation Take list](screenshots/15_3ds_max_take_list.png)

   *"No animation" is the dialog's own entry. The statistics show the file is Z-up, like 3ds Max, with its 8 textures.*

3. Choose a take, for example **Mma Kick**, and click **OK**.

![David in 3ds Max playing the Mma Kick take](media/3ds_max_take.gif)

*The Mma Kick take in 3ds Max 2027, standing upright and with his textures. 3ds Max unpacks the textures into a folder next to the file, `David_All_Animations.fbm`.*

3ds Max imports one take per import. For another take on the same character, import again with **File content** set to **Add and update animation** and choose the next take.

Do not judge the file by Windows 3D Viewer. Its animation menu shows the viewer's own effects, not the takes in your file.

## 11. When files are skipped

A file that cannot be used is left out with its reason, and the others are still merged. To show every case, we put five problem files next to one good clip, all made from the same Mixamo files:

![Results listing five skipped files, each with its reason](screenshots/12_skipped_files_report.png)

*One take exported, five skipped:*

| File | Why it is skipped |
|---|---|
| Skeleton without animation.fbx | A skeleton with no animation keys. |
| Jump and Punching.fbx | Two takes in one file; only one could be named after the file. |
| Waving (other skeleton).fbx | A bone the character does not have (`Hand_R` instead of `mixamorig:RightHand`). |
| Walking (text format).fbx | Saved as text (ASCII) FBX, which Blender cannot read. |
| Running (moved away).fbx | The file was moved after it was added to the list. |

Fix the cause and export again, or remove the row. If no file at all can be used, nothing is written. Every message is explained in [Troubleshooting](TROUBLESHOOTING.md).

## 12. Advanced settings

Click **Advanced Settings** to open it. The defaults suit most characters, including Mixamo's.

![The Advanced Settings section of the panel, with the defaults](screenshots/14_advanced_settings.png)

| Setting | Default | What it does |
|---|---|---|
| Skip Incompatible Clips | On | Leaves out a clip whose skeleton does not match the character. Off: such a clip is merged with a warning, and its motion may be wrong. |
| Clips with a different frame rate | Resample | **Resample** keeps the clip's length in seconds. **Skip** leaves the clip out. |
| Key All Bones | On | Writes keys for every bone in every take, including bones that do not move. Recommended for 3ds Max and game engines. |
| Add Leaf Bones | Off | Adds an extra end bone to each chain. Leave off for game characters. |
| Keep Result for Review | On | Keeps the merged character in the **All in One Result** scene. |
| Preview Gap | 8 | Empty frames between clips on the review timeline. It does not change the exported takes. |

There is one export mode: one take per clip. No switch can produce duplicate takes.

Every control and rule is described in the [user manual](USER_MANUAL.md).

## What was measured

Besides the pictures, this example was measured:

- **In Blender:** every take of the merged file was compared with its Mixamo source file, bone by bone and frame by frame, on all 65 bones. The largest difference was 0.003 cm.
- **In 3ds Max:** after importing the Mma Kick take, the positions of the head, both hands and both feet were read on every frame. The distances between them match the source file within 0.001 cm. Compared with the Punching and Jump clips instead, they differ by more than 70 cm, so the take holds the right motion. The head stays about 1.45 m above the ground, so the character stands upright.

Details are in [Test results](TEST_RESULTS.md#7-a-real-mixamo-character).

The Mixamo files are not included in this repository. Download them from your own Mixamo account, and check Mixamo's terms for how you may use them.

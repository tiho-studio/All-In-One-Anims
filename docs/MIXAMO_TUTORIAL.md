# Tutorial: a Mixamo character with ten animations

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/). This tutorial follows one real example from start to finish: the Mixamo character **David** and ten Mixamo animations, merged into one FBX in Blender and opened in 3ds Max.

Every picture on this page comes from that run: Blender 5.3, the add-on version 2.1.0 and 3ds Max 2027.

Contents: [1. Download from Mixamo](#1-download-the-character-and-the-animations-from-mixamo) · [2. Put the files in one place](#2-put-the-files-in-one-place) · [3. Fill in the panel](#3-fill-in-the-panel) · [4. Check the files](#4-check-the-files) · [5. Merge](#5-merge-and-export) · [6. Look at the takes in Blender](#6-look-at-the-takes-in-blender) · [7. Open the file in 3ds Max](#7-open-the-file-in-3ds-max) · [What was checked](#what-was-checked)

## 1. Download the character and the animations from Mixamo

[Mixamo](https://www.mixamo.com/) is a free Adobe service with ready-made characters and animations. You need an Adobe account.

**The character.** Choose a character on the **Characters** tab. Without selecting an animation, click **Download** and use:

| Setting | Value |
|---|---|
| Format | FBX Binary (.fbx) |
| Pose | T-pose |

The file is named after Mixamo's internal name for the character. For David it was `Ch28_nonPBR.fbx`. We renamed it `David_Tpose.fbx`; the name of this file does not matter to the add-on.

**The animations.** On the **Animations** tab, with the same character selected, click an animation, then **Download**, and use:

![Mixamo's download settings: FBX Binary, Without Skin, 30 frames per second, no keyframe reduction](screenshots/mixamo/01_mixamo_download_settings.png)

| Setting | Value | Why |
|---|---|---|
| Format | FBX Binary (.fbx) | Blender reads only binary FBX. |
| Skin | **Without Skin** | The character already carries the mesh. The files stay small. |
| Frames per Second | 30 | Use the same rate for all clips. Other rates work too; the add-on resamples them. |
| Keyframe Reduction | none | Keeps every frame exactly as Mixamo made it. |

Mixamo names each file after the animation, and the add-on names each take after its file. The ten clips used here: Breathing Idle, Walking, Running, Jump, Punching, Mma Kick, Reaction, Dying, Waving and Hip Hop Dancing.

Walking and Running were downloaded without Mixamo's **In Place** option, so they travel forward. The add-on keeps that root motion. Tick **In Place** on Mixamo if your game moves the character itself.

## 2. Put the files in one place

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

Spaces in file names are fine. The take is named exactly like the file, without `.fbx`.

## 3. Fill in the panel

1. Open Blender and the panel: in the 3D Viewport press **N** and click the **All in One FBX Character** tab. (Not installed yet? See [Quick setup](QUICK_SETUP.md).)
2. **1. Character**: click the folder icon and choose `David_Tpose.fbx`.
3. **2. Animations**: click **+**, go into `Animations`, press **A** to select every file, and click **Add Animation Files**.

   ![Blender's file browser with the ten Mixamo animation files selected](screenshots/mixamo/02_select_mixamo_animations.png)

4. **3. Output**: the add-on suggests `David_Tpose_All_Animations.fbx` next to the character. We chose `Merged/David_All_Animations.fbx` instead.

![The panel with the character, ten animations and the output filled in](screenshots/mixamo/03_panel_ready.png)

*Ready: one character, ten animations, one output file.*

## 4. Check the files

Click **Check Files**. Nothing is imported or written; the add-on only reads the files.

![Results of Check Files: ten files ready, with length, frame rate and take name for each](screenshots/mixamo/04_check_files.png)

*Ten files ready. Each line shows the length, the frame rate and the take name it will get.*

## 5. Merge and export

Click **Merge and Export FBX**. With David and ten clips this took about five seconds.

![The merged character mid-kick in Blender, with the Results panel](screenshots/mixamo/05_merged_result.png)

*Done: `Exported 10 take(s), skipped 0.` Blender now shows the merged result. Your own scene is untouched; **Back to My Scene** returns to it.*

The report, shortened where the same line repeats for every clip (**Copy Report** gives the full text):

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

**Why every clip says "rebuilt".** A Mixamo animation downloaded *Without Skin* stores the skeleton in the first pose of the animation, not in the T-pose. The add-on notices that and rebuilds each clip from the absolute position of every bone, so the motion is the same as in the file. This is expected for Mixamo; you do not need to do anything. (The frame counts are lengths: a clip with keys on frames 1 to 49 is 48 frames long.)

## 6. Look at the takes in Blender

Open the **Animation** workspace at the top of the window and switch the bottom editor to **Nonlinear Animation**. Each take is one strip, named after its file.

![The NLA editor with one strip per Mixamo animation, and David mid-dance](screenshots/mixamo/06_review_nla_takes.png)

*Ten strips, one per take, played one after another for review. In the FBX, each take starts at zero and has its own length.*

## 7. Open the file in 3ds Max

1. **File > Import > Import** and choose `David_All_Animations.fbx`.
2. In the FBX import dialog, set **File content** to **Add** for an empty scene, make sure **Animation** is ticked, and open **Extra Options > Animation Take**. All ten takes are listed by name.

   ![The 3ds Max FBX import dialog with the ten takes in the Animation Take list](screenshots/mixamo/07_3ds_max_take_list.png)

3. Choose a take, for example **Mma Kick**, and click **OK**.

![David in 3ds Max on frame 22 of the Mma Kick take](screenshots/mixamo/08_3ds_max_mma_kick.png)

*3ds Max 2027, frame 22 of the Mma Kick take.*

3ds Max imports one take per import. For another take on the same character, import again with **File content** set to **Add and update animation** and choose the next take.

**Axis note.** With the import settings used here, the character stood along the Y axis in 3ds Max, which is why the picture is taken from the top view. If your character lies down in 3ds Max, set the up axis in the FBX import dialog under **Advanced Options > Axis Conversion**.

## What was checked

Besides the pictures above, this run was measured:

- **In Blender:** every take of the merged file was compared with its Mixamo source file, bone by bone and frame by frame, on all 65 bones. The largest difference was 0.003 cm.
- **In 3ds Max:** after importing the Mma Kick take, the positions of the head, both hands and both feet were read on every frame. The distances between them match the source file within 0.001 cm. Compared with the Punching and Jump clips instead, they differ by more than 70 cm, so the take really holds the Mma Kick motion.

Details are in [Test results](TEST_RESULTS.md#7-a-real-mixamo-character).

The Mixamo files are not included in this repository. Download them from your own Mixamo account, and check Mixamo's terms for how you may use them.

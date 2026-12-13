# Quick tutorial

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/). Your first merged file in about five minutes. The pictures show a real example: the Mixamo character David with ten Mixamo animations. The same example, from the Mixamo download to 3ds Max, is in the [Mixamo tutorial](MIXAMO_TUTORIAL.md).

## Before you start

You need:

- one FBX with your character in T-pose, **with** its mesh and skin weights;
- one FBX per animation, exported from the **same skeleton**. These do not need a mesh;
- the add-on installed ([Quick setup](QUICK_SETUP.md)).

Name each animation file the way you want its take to be called. `Mma Kick.fbx` becomes the take `Mma Kick`.

## Steps

1. In Blender's 3D Viewport press **N**, then click the **All in One FBX Character** tab.
2. Under **1. Character**, click the folder icon and choose the T-pose FBX.
3. Under **2. Animations**, click **+**. Select all your animation files (press **A**, or click the first and Shift-click the last) and click **Add Animation Files**.

   ![File browser with ten animation files selected](screenshots/mixamo/02_select_mixamo_animations.png)

4. Under **3. Output**, keep the suggested file name or choose your own.

   ![The panel with the character, ten animations and the output path filled in](screenshots/mixamo/03_panel_ready.png)

5. Click **Merge and Export FBX**.

6. Read **Results**. A check mark and `Exported 10 take(s), skipped 0.` means the file is written and was verified.

   ![The merged character in Blender and the Results panel](screenshots/mixamo/05_merged_result.png)

That is all. Your merged FBX is at the output path. Blender now shows the merged character in a scene named **All in One Result** so you can play the takes. Click **Back to My Scene** to return to what you had open.

## If something was skipped

A warning triangle in **Results** means at least one file was left out. Each skipped file is listed with its reason, and the rest are still exported. [Troubleshooting](TROUBLESHOOTING.md) explains every message.

## Checking the file in 3ds Max

**File > Import > Import**, choose the merged FBX and open **Animation > Extra Options > Animation Take** in the import dialog. Every take is listed there by name.

![The 3ds Max FBX import dialog with the ten takes listed](screenshots/mixamo/07_3ds_max_take_list.png)

*3ds Max 2027. The ten takes of the merged file, plus the dialog's own "No animation" entry.*

## Next

- [Mixamo tutorial](MIXAMO_TUTORIAL.md): this example step by step, including the Mixamo download settings and the result in 3ds Max.
- [Full tutorial](FULL_TUTORIAL.md): every option, including adding a whole folder, checking files first and the advanced settings.
- [User manual](USER_MANUAL.md): every control and every rule the add-on follows.

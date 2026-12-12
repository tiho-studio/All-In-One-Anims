# Quick tutorial

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/). Your first merged file in about five minutes. For every option and more explanation, see the [full tutorial](FULL_TUTORIAL.md).

## Before you start

You need:

- one FBX with your character in T-pose, **with** its mesh and skin weights;
- one FBX per animation, exported from the **same skeleton**. These do not need a mesh;
- the add-on installed ([Quick setup](QUICK_SETUP.md)).

Name each animation file the way you want its take to be called. `Sailor_Run.fbx` becomes the take `Sailor_Run`.

## Steps

1. In Blender's 3D Viewport press **N**, then click the **All in One FBX Character** tab.

   ![The empty panel in the 3D Viewport sidebar](screenshots/04_sidebar_panel.png)

2. Under **1. Character**, click the folder icon and choose the T-pose FBX.
3. Under **2. Animations**, click **+**. Select all your animation files (click the first, Shift-click the last) and confirm.

   ![File browser with four animation files selected](screenshots/05_select_animation_files.png)

4. Under **3. Output**, check the suggested file name or choose your own.

   ![The panel with the character, four animations and the output path filled in](screenshots/06_inputs_and_output.png)

5. Click **Merge and Export FBX**.

6. Read **Results**. A check mark and `Exported 4 take(s), skipped 0.` means the file is written and was verified.

   ![The Results panel listing four exported takes](screenshots/09_export_result.png)

That is all. Your merged FBX is at the output path. Blender now shows the merged character in a scene named **All in One Result** so you can play the takes. Click **Back to My Scene** to return to what you had open.

## If something was skipped

A warning triangle in **Results** means at least one file was left out. Each skipped file is listed with its reason, and the rest are still exported. [Troubleshooting](TROUBLESHOOTING.md) explains every message.

## Checking the file in 3ds Max

**File > Import > Import**, choose the merged FBX and open **Animation > Extra Options > Animation Take** in the import dialog. Every take is listed there by name.

![The 3ds Max FBX import dialog with the Animation Take list open](screenshots/14_3ds_max_animation_take_list.png)

*3ds Max 2027. The four takes of the merged file, plus the dialog's own "No animation" entry.*

## Next

- [Full tutorial](FULL_TUTORIAL.md): every step, including adding a whole folder, checking files first and the advanced settings.
- [User manual](USER_MANUAL.md): every control and every rule the add-on follows.

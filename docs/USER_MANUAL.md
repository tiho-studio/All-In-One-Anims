# User manual

**Game Character All in One** 2.1.1, a free Blender add-on by [tiho.studio](https://tiho.studio/).

Blender sidebar tab: **All in One FBX Character**. Panel: **Game Character All in One**.

New here? Start with the [quick start](QUICK_START.md), the [quick tutorial](QUICK_TUTORIAL.md) or the [full tutorial](FULL_TUTORIAL.md). This manual is the reference.

Contents: [What it does](#what-it-does) · [The panel](#the-panel) · [The rules it follows](#the-rules-it-follows) · [Preparing your files](#preparing-your-files) · [Using the merged file](#using-the-merged-file) · [FAQ](#faq) · [Known limits](#known-limits)

## What it does

Input:

- one **character FBX**: mesh, skin weights and skeleton, in T-pose;
- any number of **animation FBX files** for the same skeleton.

Output: one FBX with the character's mesh, skin, skeleton, materials and textures, plus one animation take for each animation file that could be used. Each take is named after its file.

![David playing all ten takes of a merged file](media/all_takes.gif)

It is a merging tool, not a retargeter. It does not rename bones or adapt motion to a different skeleton.

## The panel

![The panel with every section visible](screenshots/14_advanced_settings.png)

*The whole panel, with Advanced Settings open.*

### Credit row

**tiho.studio** opens [https://tiho.studio/](https://tiho.studio/) in your browser when you click it. The add-on never opens it by itself. Next to it is the version number.

### 1. Character

The skinned T-pose FBX. It is only read, never changed. Choosing it fills in **3. Output** with a suggested name if that field is empty.

### 2. Animations

The list of animation files. The number in the heading counts the rows that have a path.

| Control | What it does |
|---|---|
| **+** | Opens the file browser. Select one or many files and confirm. |
| Folder | Adds every `.fbx` in the folder you choose, alphabetically. Sub-folders are not searched. The character file is left out. |
| **−** | Removes the selected row. Files on disk are never deleted. |
| **⌄** > Add Empty Row (Type a Path) | Adds a row you fill in by typing or pasting a path in the field under the list. |
| **⌄** > Remove Missing and Empty Rows | Removes rows whose file no longer exists and rows without a path. |
| **⌄** > Clear Animation List | Removes every row. |
| Field under the list | Shows and edits the path of the selected row. |

A row marked **(missing)** points to a file that cannot be found.

### 3. Output

Where the merged FBX is saved. It must end in `.fbx` and must not be the character or one of the animation files.

### Check Files

Reads every file and reports what it finds, without importing or writing anything: length, frame rate and take name of each clip, and any problem that can be seen from the file alone.

### Merge and Export FBX

Does the merge. If the output file exists you are asked before it is replaced.

### Advanced Settings

| Setting | Default | What it does |
|---|---|---|
| Skip Incompatible Clips | On | Leaves out clips whose skeleton does not match the character (see [Skeleton check](#skeleton-check)). Off: such clips are merged with a warning. |
| Clips with a different frame rate | Resample | What happens to a clip whose frame rate differs from the output's. |
| Key All Bones | On | Keys on every bone in every take. |
| Add Leaf Bones | Off | Adds an end bone to every chain. |
| Keep Result for Review | On | Keeps the merged character in the **All in One Result** scene. |
| Preview Gap | 8 | Frames between clips in the review scene only. |

### Results

The outcome of the last check or export. Problems are listed first. **Copy Report** copies the full text. **Open Folder** opens the folder of the merged file. The same text is printed to Blender's console (**Window > Toggle System Console** on Windows).

## The rules it follows

The add-on behaves the same way every time. These are its rules.

### Take names

- A take is named after its source file, without `.fbx`.
- If two files have the same name (for example `A/Idle.fbx` and `B/Idle.fbx`; upper and lower case count as the same), the first one in the list keeps the name and later ones get `_02`, `_03` and so on. A warning tells you.
- Names longer than 63 bytes are shortened to fit, with a warning. Plain letters and digits are one byte each; accented and non-Latin characters are more.
- Spaces and non-English characters in names are kept.

### Which files are used

A file is skipped, with its reason shown, when:

- it cannot be found, is empty or damaged, or is not an FBX;
- it is a text (ASCII) FBX, or older than FBX 7.1;
- it contains no animation keys, or no skeleton;
- it contains more than one take;
- it is the character file itself;
- its skeleton does not match the character and **Skip Incompatible Clips** is on.

A file listed twice is used once. Empty rows are ignored.

If no file can be used, nothing is exported and no file is written.

### Skeleton check

A clip matches the character when:

- every bone it animates exists on the character, under the same name;
- bones with the same name have the same parent;
- the skeletons have the same scale and the same up-axis;
- the bones are the same distance from their parents (the same proportions). One bone held away from its rest position, such as lowered hips in a sitting clip, is accepted with a warning. Bones whose position is animated, such as the hips or a root-motion bone, are not judged this way.

Bones that exist on the character but not in the clip are fine. They stay in their rest position.

### Clips saved in a different pose

An animation-only FBX has no bind pose. Blender therefore treats the pose the file was saved in, usually its first frame, as its rest pose. Copying such an animation onto the character directly would bend every bone by the difference.

The add-on detects this and rebuilds the clip from the absolute position and rotation of every bone, so the motion comes out the same as in the source file. **Results** says `the motion was rebuilt on the character's rest pose` for those clips. You do not need to do anything.

### Frame rate

- The first clip that is used sets the frame rate of the merged file.
- A clip with another frame rate is resampled: it keeps its length in seconds and is sampled at the output frame rate. A warning tells you. Choose **Skip** in Advanced Settings to leave such clips out instead.
- The frame rate of the scene you have open in Blender plays no part and is not changed.

### Length and timing

- Each take starts at time zero and is as long as the keyed part of its clip. Empty time before the first key is not kept.
- Each clip plays exactly once. Nothing is looped or repeated.
- Motion is sampled once per frame.

### Root motion

Movement on a root bone, or on the skeleton object itself, is carried over as it is. A clip that travels in its source file travels in the take; a clip that stays in place stays in place.

### Your scene and files

- The merge runs in a temporary scene. The scene you have open, its objects and your animations are not changed or deleted.
- Input files are only read.
- The output is first written to a temporary file next to it (`name.gcaio_tmp.fbx`), read back and verified. Only then does it replace the output path. If anything fails, the temporary file is removed and an existing output file is left as it was.
- An existing output file is replaced only after you confirm.
- With **Keep Result for Review** on, the merged character stays in a scene named **All in One Result**. That scene and its contents are replaced at the next export. Do not build your own work in it.

### The written file

- Z up, like 3ds Max, in the units of the character file. Applications that use Y up, such as Unity, convert it when they import it.
- Textures stored inside the character FBX, or used by its materials, are stored inside the merged FBX, so other programs find them. 3ds Max unpacks them into a folder next to the file (`<name>.fbm`).

### Verification

After writing, the add-on reads the file back and checks that:

- the takes in the file are exactly the accepted clips, by name, with no duplicates and no extras;
- every take contains animation curves;
- every take has the expected length;
- the skeleton and the skinned meshes are all present.

If a check fails, the file is discarded and **Results** shows an error.

## Preparing your files

### Character (Character Creator, AccuRig)

- Export an FBX with the mesh, skin weights and skeleton.
- Use the T-pose or the bind pose.
- Keep the skeleton exactly as the one you animate on. Do not rename or remove bones after exporting animations.

### Animations (Cascadeur and others)

- Animate on the same skeleton you exported as the character.
- Export each animation to its own FBX. Give the file the name the take should have.
- Export binary FBX with baked keys on the bones. Controllers, constraints and other rig logic are not transferred; only the resulting bone motion is.
- Use the same units as for the character.
- Put root motion on the root bone if your target application expects it there.
- The clip does not have to start in T-pose.

### Checklist

- [ ] One character FBX with mesh and skin.
- [ ] One FBX per animation, named as the take should be named.
- [ ] Same skeleton, same units.
- [ ] Binary FBX.

## Using the merged file

### 3ds Max

**File > Import > Import**, then **Animation > Extra Options > Animation Take** in the FBX dialog lists the takes by name. 3ds Max loads one take per import. To add another take to a character already in the scene, import again with **File content** set to **Add and update animation**.

Tested with a Mixamo character: 3ds Max 2027 lists the takes by their file names, and an imported take stands upright, shows its textures and moves exactly like its source clip. See the [full tutorial](FULL_TUTORIAL.md#10-open-the-file-in-3ds-max) and [Test results](TEST_RESULTS.md#3-3ds-max).

![David playing the Mma Kick take in 3ds Max](media/3ds_max_take.gif)

### Unity and Unreal Engine

Both read FBX takes as separate animation clips, named after the takes. This has **not** been tested with files from this add-on. Please treat it as expected behaviour, not a verified result, and report what you find.

### Blender

Importing the merged FBX gives one Action per take, named `Armature|TakeName`.

## FAQ

**Does it change my Blender scene?**
No. It works in a temporary scene and, if you keep the result, adds one scene named **All in One Result**.

**Do the animation files need the mesh?**
No. Files with a mesh work too; the mesh in them is ignored.

**Can I merge clips made for a different skeleton?**
No. Retarget them to your character's skeleton first, in a tool made for that.

**Why was a clip rebuilt?**
It was saved in a pose other than the character's T-pose, which is normal for animation-only files. See [Clips saved in a different pose](#clips-saved-in-a-different-pose).

**Can I change the order of the takes?**
The list order is the order on the review timeline. Applications usually sort the takes in an FBX themselves.

**The take name has `_02` at the end.**
Two files had the same name. Rename one of them and export again.

**Are textures included?**
Yes. The textures of the character are stored inside the merged FBX (since version 2.1.1). The file gets larger by the size of the textures: the Mixamo example is 57 MB.

**Does it send any data anywhere?**
No. It makes no network requests.

**Is it really free?**
Yes. It is free of charge and released under the GPL, version 3 or later.

## Known limits

- No retargeting and no bone renaming.
- One take per animation file. Files with several takes are skipped.
- Only bone animation, and animation of the skeleton object, is transferred. Shape-key (morph) animation, and animation of cameras or other objects in a clip, is not.
- Text (ASCII) FBX and FBX older than version 7.1 cannot be used.
- Take names are limited to 63 bytes.
- If your `.blend` already contains an object with the same name as one in the character FBX, the merged file gets that object as `Name.001`. A warning tells you; use a new, empty Blender file to avoid it.
- Tested on Blender 5.3.0 on Windows (and in the background on Linux), with synthetic test characters and a real Mixamo character with ten Mixamo animations. Real Character Creator, AccuRig and Cascadeur files, older Blender versions, macOS, Linux desktops, Unity and Unreal have not been tested. See [Test results](TEST_RESULTS.md).

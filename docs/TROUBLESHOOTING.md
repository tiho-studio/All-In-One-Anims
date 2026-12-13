# Troubleshooting

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/).

Start with the **Results** section of the panel. Every problem is listed there with its reason. **Copy Report** copies the full text, which is the most useful thing to include when you ask for help.

![The Results panel listing skipped files with their reasons](screenshots/12_skipped_files_report.png)

*Five problem files next to one good Mixamo clip. The good clip was still exported. What each file was is explained in the [full tutorial](FULL_TUTORIAL.md#11-when-files-are-skipped).*

## Messages about a skipped file

Each of these starts with `SKIPPED` and the file name. The other files are still merged.

| Message | What it means | What to do |
|---|---|---|
| `file not found` | The path in the list no longer exists. | The file was moved, renamed or is on a drive that is not connected. Remove the row and add the file again. **⌄ > Remove Missing and Empty Rows** clears all such rows. |
| `not an .fbx file` | The path does not end in `.fbx`. | Choose an FBX file. |
| `this is not an FBX file` | The file has an `.fbx` name but other content. | Export it again from your animation tool. |
| `this is an ASCII (text) FBX` | The file was saved as text. Blender only reads binary FBX. | Export again and choose **Binary** in the FBX export options. |
| `the file is empty`, `the file is truncated or corrupt` | The file is incomplete. | The export or a copy was interrupted. Export it again. |
| `FBX version ... is too old` | The file uses an FBX format older than 7.1. | Export again with a current FBX version. |
| `no animation keys were found in this file` | The file holds a skeleton but no animation. | Check that animation export was switched on, and that the time range was not empty. |
| `no skeleton was found in this file` | There are no bones in the file. | Export the skeleton with the animation. |
| `the file holds N takes` | The file contains several animations. | Export each animation to its own FBX. |
| `this is the character file, not an animation` | The character FBX is also in the animation list. | Remove that row. |
| `N animated bone(s) do not exist on the character` | The clip moves bones the character does not have. The first few are named. | The clip was made on a different skeleton, or bones were renamed. Export the clip from the character's own skeleton. |
| `N bone(s) have a different parent` | The bones are connected differently than on the character. | Same as above: the skeletons differ. |
| `the skeleton proportions differ on N bone(s)` | Bones are at different distances from their parents. | The clip was made for a character of a different size or build. Retarget it to your character first. |
| `the skeleton scale differs` | One file is, for example, in centimetres and the other in metres. | Export the character and the animations with the same unit setting. |
| `the skeleton root is rotated differently` | The files were exported with different up-axis settings. | Use the same axis settings for every export. |
| `frame rate is X FPS but the output is Y FPS` | You chose **Skip** for clips with a different frame rate. | Choose **Resample** in Advanced Settings, or export the clip at the same frame rate. |
| `Blender could not import the file` | Blender's importer failed on this file. | Try importing the file by hand with **File > Import > FBX** to see Blender's own message. |
| `Blender cannot store the take name` | Blender changed the name. | Rename the file using plain letters, digits and underscores. |

If you are sure a clip belongs to the character but it is still reported as incompatible, turn off **Skip Incompatible Clips** in Advanced Settings and export again. The clip is merged with a warning. Look at the result carefully before using it.

## Messages that stop the export

Nothing is written when one of these appears.

| Message | What to do |
|---|---|
| `Choose the skinned T-pose character FBX first.` | Fill in **1. Character**. |
| `Character FBX not found` | The path is wrong or the drive is not connected. |
| `The character FBX has no skinned mesh.` | You chose an animation-only file. Choose the FBX that holds the mesh and skin. |
| `The character FBX has no skeleton` | The file has no bones. Export the character with its skeleton. |
| `Character FBX cannot be used: ...` | The reason follows the colon; the table above explains it. |
| `Add at least one animation FBX.` | The list is empty. |
| `None of the listed animation files can be used.` | Every file was skipped. Read the reason for each one. |
| `Choose where to save the output FBX.` | Fill in **3. Output**. |
| `The output file name must end in .fbx.` | Add `.fbx` to the name. |
| `The output would overwrite one of the input files.` | Choose a different output name. |
| `The output path is a folder.` | Add a file name after the folder. |
| `The output file already exists` | Appears when the export is started from a script without consent to overwrite. From the panel you are asked instead. |
| `No animation could be used, so no file was written.` | Every clip was skipped during the merge. Read the reasons above this line. |
| `The exported file failed verification and was discarded.` | The file Blender wrote did not contain what was expected. The lines above say what differed. Your previous output file is untouched. Please report this with the copied report. |
| `Another copy of Game Character All in One is already enabled.` | Two versions are installed. Remove the old one in Preferences > Add-ons and restart Blender. See [Installation](INSTALLATION.md). |
| `Blender's FBX importer is not available.` | Enable **FBX format** in Preferences > Add-ons. |

## Warnings

The export still happened. Decide whether the result is what you want.

| Message | Meaning |
|---|---|
| `Listed twice, used once` | The same file is in the list more than once. |
| `the take is named 'X' (the name 'Y' is too long or already used)` | Two files share a name, or the name is longer than 63 bytes. |
| `resampled from X to Y FPS` | The clip had a different frame rate. Its length in seconds is kept. |
| `nothing moves in this clip (a held pose)` | The clip has keys but no change. That is fine if it is meant to be a pose. |
| `'Bone' stays at a different distance from its parent` | One bone is offset for the whole clip, as hips are in a sitting clip. If you did not intend that, the skeletons differ. |
| `... The motion may be wrong.` | The clip does not match the character and was merged because **Skip Incompatible Clips** is off. |
| `'Name' already exists in this .blend` | Your Blender file has an object with the same name as one in the character FBX, so it was exported as `Name.001`. Use a new, empty Blender file. |

## Other situations

**The take list in my application shows something else.**
Make sure you opened the newly written file. Check the list in the 3ds Max FBX import dialog (**Animation > Extra Options > Animation Take**), not in Windows 3D Viewer, whose animation menu shows its own effects.

**The character lies on its back in 3ds Max.**
Files from version 2.1.0 were Y up, and 3ds Max laid the animated character down. Version 2.1.1 writes Z-up files. Update the add-on ([Installation](INSTALLATION.md)) and merge again.

**The character is plain white or grey in 3ds Max.**
Files from version 2.1.0 did not contain the textures. Update to 2.1.1 and merge again; the textures are then inside the file. 3ds Max unpacks them into a folder next to the file (`<name>.fbm`). If you still see no textures, set the viewport to show materials with maps.

**3ds Max only loads one animation.**
That is how its FBX import works: one take per import. Choose the take in the dialog. Import again with **Add and update animation** for the next one.

**A limb is twisted or the character is deformed.**
The skeletons differ. With **Skip Incompatible Clips** on, such clips are normally skipped. If you turned it off, turn it back on and read why the clip is rejected.

**The character does not move at all in a take.**
Check **Results** for `nothing moves in this clip`. If it is there, the source file itself has no motion.

**The export takes very long.**
Every frame of every clip is sampled on the whole skeleton, and the character mesh is processed. Long clips and heavy meshes take time. Blender does not respond until it is done.

**Nothing happens when I click the tiho.studio button.**
The button asks your system to open https://tiho.studio/ in the default browser. If no default browser is set, nothing opens.

**I closed the review scene by mistake / I am stuck in the result scene.**
Click **Back to My Scene** in the panel, or pick your scene in the scene selector at the top right of the Blender window.

## Asking for help

Open an issue at [github.com/tiho-studio/All-In-One-Anims/issues](https://github.com/tiho-studio/All-In-One-Anims/issues) and include:

- the text from **Copy Report**;
- your Blender version and operating system;
- which tools made the character and the animation files.

Do not attach private characters. A description is enough to start with.

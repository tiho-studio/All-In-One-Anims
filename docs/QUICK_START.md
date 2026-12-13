# Quick start

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/). Everything on one page. Each part links to a page with pictures.

## What it does

You give it one skinned T-pose character FBX and any number of animation FBX files made for the same skeleton. It writes one FBX with the character, its textures and one animation take per file, named after the file. `Mma Kick.fbx` becomes the take `Mma Kick`.

![David playing all ten takes of a merged file](media/all_takes.gif)

*One Mixamo character and ten Mixamo animations, merged into one FBX with ten takes.*

## What you need

| | |
|---|---|
| Blender | 5.3 or newer |
| Character | One FBX with mesh, skin weights and skeleton, in T-pose |
| Animations | One binary FBX per animation, same skeleton, same units, named as the take should be named |

## Set it up (once)

1. Download [game_character_all_in_one.py](https://github.com/tiho-studio/All-In-One-Anims/releases/latest/download/game_character_all_in_one.py) (always the newest version).
2. Blender: **Edit > Preferences > Add-ons > ⌄ > Install from Disk...**, pick the file.
3. Tick **Game Character All in One**.

With pictures: [Quick setup](QUICK_SETUP.md).

## Use it

1. 3D Viewport: press **N**, open the **All in One FBX Character** tab.
2. **1. Character**: choose the T-pose FBX.
3. **2. Animations**: click **+** and select all animation files.
4. **3. Output**: keep the suggested name or choose another.
5. Click **Merge and Export FBX**, then read **Results**.

![The workflow in Blender: open the panel, add the files, check, merge, play the takes](media/workflow.gif)

With pictures: [Quick tutorial](QUICK_TUTORIAL.md).

## What you get

- The merged FBX at the output path, read back and verified before it was saved there.
- A scene named **All in One Result** to play the takes. **Back to My Scene** returns to your own scene, which was not changed.
- Files that could not be used are listed in **Results** with the reason. See [Troubleshooting](TROUBLESHOOTING.md).

## Where to go next

| I want to... | Read |
|---|---|
| Install, update or remove the add-on | [Installation](INSTALLATION.md) |
| Follow a real example, from Mixamo to 3ds Max, with every option | [Full tutorial](FULL_TUTORIAL.md) |
| Look up a control or a rule | [User manual](USER_MANUAL.md) |
| Understand a message | [Troubleshooting](TROUBLESHOOTING.md) |
| Know how it works inside | [Technical documentation](TECHNICAL_DOCUMENTATION.md) |
| See what was tested | [Test results](TEST_RESULTS.md) |

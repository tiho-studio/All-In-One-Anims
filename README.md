# Game Character All in One

A free Blender add-on by **[tiho.studio](https://tiho.studio/)**.

Give it one skinned T-pose character FBX and any number of animation FBX files made for the same skeleton. It writes one FBX that contains the character and **one named animation take per file**, ready for 3ds Max or a game engine.

![The add-on panel in Blender's sidebar after a successful export](docs/screenshots/09_export_result.png)

*The panel in the 3D Viewport sidebar after merging four clips. Real capture, Blender 5.3.*

## What you get

- **One take per file, named after the file.** `Idle.fbx` becomes the take `Idle`. No `Take 001`, no duplicates, no extra T-pose take.
- **Your scene is left alone.** The merge runs in a temporary scene. Nothing in the scene you have open is deleted or changed.
- **Problems are reported, not hidden.** Missing files, files without animation, files with several takes, text-format FBX and skeletons that do not match are skipped with a reason. If nothing can be used, no file is written.
- **The result is checked.** The written FBX is read back and its takes, skeleton and skin are compared with what was meant to be written before it replaces your output file.
- **Made for artists who do not use Blender daily.** Three inputs, one button.

This is a merging tool, not a retargeter. The animation files must use the same bone names, hierarchy and proportions as the character.

## Install

1. Get `game_character_all_in_one.py`: from the [Releases page](https://github.com/tiho-studio/All-In-One-Anims/releases) once a release is published. Until then, download [`addon/__init__.py`](addon/__init__.py) and rename it to `game_character_all_in_one.py` (it is the same file), or build it with `python scripts/build.py`.
2. In Blender: **Edit > Preferences > Add-ons**, open the **⌄** menu at the top right, choose **Install from Disk...** and pick the file.
3. Tick the checkbox next to **Game Character All in One**.

Details, updating and removing: [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Use

1. In the 3D Viewport press **N** and open the **All in One FBX Character** tab.
2. **1. Character**: choose the skinned T-pose FBX.
3. **2. Animations**: press **+** and select all your animation FBX files at once.
4. **3. Output**: choose where to save the merged FBX.
5. Press **Merge and Export FBX** and read the **Results**.

Five-minute walkthrough: [docs/QUICK_START.md](docs/QUICK_START.md). Every step with screenshots: [docs/FULL_TUTORIAL.md](docs/FULL_TUTORIAL.md).

## Documentation

| Document | What it covers |
|---|---|
| [Installation](docs/INSTALLATION.md) | Install, update, remove, moving from version 2.0 |
| [Quick start](docs/QUICK_START.md) | The shortest path to a merged file |
| [Full tutorial](docs/FULL_TUTORIAL.md) | Every step, illustrated |
| [User manual](docs/USER_MANUAL.md) | Every control, the rules the add-on follows, preparing files, FAQ, limits |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Each message and what to do about it |
| [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md) | How it works inside, for developers |
| [Test results](docs/TEST_RESULTS.md) | What was tested, on what, and what was not |
| [Changelog](CHANGELOG.md) | Version history |

## What has been tested

| Tested | Result |
|---|---|
| Blender 5.3.0 on Windows 11 | 46 automated integration tests and 20 install checks pass |
| 3ds Max 2027, FBX plug-in 2020.3.9 | The import dialog lists one take per source file, with the file names |

Not tested yet: Blender versions older than 5.3, macOS and Linux desktops, Unity and Unreal imports, and real Character Creator, AccuRig or Cascadeur files (the tests use a synthetic character made by the test scripts). The full account is in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Privacy

The add-on reads the FBX files you choose and writes the FBX you ask for. It makes no network requests and collects nothing. The **tiho.studio** button opens [https://tiho.studio/](https://tiho.studio/) in your browser, and only when you click it.

## License and credit

Free of charge, released under the [GNU General Public License v3.0 or later](LICENSE).

Made and maintained by [tiho.studio](https://tiho.studio/). Bug reports and requests: [GitHub issues](https://github.com/tiho-studio/All-In-One-Anims/issues).

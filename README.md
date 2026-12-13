# Game Character All in One

[![Tests](https://github.com/tiho-studio/All-In-One-Anims/actions/workflows/tests.yml/badge.svg)](https://github.com/tiho-studio/All-In-One-Anims/actions/workflows/tests.yml)
[![Blender 5.3+](https://img.shields.io/badge/Blender-5.3%2B-e87d0d)](docs/TEST_RESULTS.md)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)

A free Blender add-on by **[tiho.studio](https://tiho.studio/)**.

Give it one skinned T-pose character FBX and any number of animation FBX files made for the same skeleton. It writes one FBX that contains the character, its textures and **one named animation take per file**, ready for 3ds Max or a game engine.

![The Mixamo character David playing all ten takes of one merged FBX](docs/media/all_takes.gif)

*One Mixamo character and ten Mixamo animations, merged into one FBX with ten takes. Rendered in Blender from the file the add-on wrote. Step by step: [Full tutorial](docs/FULL_TUTORIAL.md).*

## What you get

- **One take per file, named after the file.** `Mma Kick.fbx` becomes the take `Mma Kick`. No `Take 001`, no duplicates, no extra T-pose take.
- **Ready for 3ds Max.** The file is Z up and carries the character's textures, so the character stands and looks right after import.
- **Your scene is left alone.** The merge runs in a temporary scene. Nothing in the scene you have open is deleted or changed.
- **Problems are reported, not hidden.** Missing files, files without animation, files with several takes, text-format FBX and skeletons that do not match are skipped with a reason. If nothing can be used, no file is written.
- **The result is checked.** The written FBX is read back and its takes, skeleton and skin are compared with what was meant to be written before it replaces your output file.
- **Made for artists who do not use Blender daily.** Three inputs, one button.

This is a merging tool, not a retargeter. The animation files must use the same bone names, hierarchy and proportions as the character.

## Install

1. Download **[game_character_all_in_one.py](https://github.com/tiho-studio/All-In-One-Anims/releases/latest/download/game_character_all_in_one.py)** (always the latest version). All files and notes of each version: [latest release](https://github.com/tiho-studio/All-In-One-Anims/releases/latest).
2. In Blender: **Edit > Preferences > Add-ons**, open the **⌄** menu at the top right, choose **Install from Disk...** and pick the file.
3. Tick the checkbox next to **Game Character All in One**.

With pictures: [Quick setup](docs/QUICK_SETUP.md). Updating, removing and moving from version 2.0: [Installation](docs/INSTALLATION.md).

## Use

1. In the 3D Viewport press **N** and open the **All in One FBX Character** tab.
2. **1. Character**: choose the skinned T-pose FBX.
3. **2. Animations**: press **+** and select all your animation FBX files at once.
4. **3. Output**: choose where to save the merged FBX.
5. Press **Merge and Export FBX** and read the **Results**.

![The workflow in Blender: open the panel, add the files, check, merge, play the takes](docs/media/workflow.gif)

With pictures: [Quick tutorial](docs/QUICK_TUTORIAL.md). Every step and option, from the Mixamo download to 3ds Max: [Full tutorial](docs/FULL_TUTORIAL.md).

In 3ds Max, the import dialog lists every take by name. Pick one and click **OK**:

![David playing the Mma Kick take in 3ds Max 2027](docs/media/3ds_max_take.gif)

## Documentation

**Offline manual:** every page below, with all screenshots, in one page that works without internet. Open [`docs/manual/index.html`](docs/manual/index.html) from a downloaded copy of this repository (**Code > Download ZIP**), or download the single-file [Game_Character_All_in_One_Manual.html](https://github.com/tiho-studio/All-In-One-Anims/releases/latest/download/Game_Character_All_in_One_Manual.html) from the latest release.

| Start here | |
|---|---|
| [Quick start](docs/QUICK_START.md) | Everything on one page, in a minute |
| [Quick setup](docs/QUICK_SETUP.md) | Install and enable, with pictures |
| [Quick tutorial](docs/QUICK_TUTORIAL.md) | Your first merged file in five minutes |

| Learn and look up | |
|---|---|
| [Full tutorial](docs/FULL_TUTORIAL.md) | A real Mixamo character and ten animations: every step and option, up to 3ds Max |
| [Installation](docs/INSTALLATION.md) | Both download types, update, remove, moving from version 2.0 |
| [User manual](docs/USER_MANUAL.md) | Every control, the rules the add-on follows, preparing files, FAQ, limits |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Each message and what to do about it |

| For developers | |
|---|---|
| [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md) | How it works inside, building, tests |
| [Test results](docs/TEST_RESULTS.md) | What was tested, on what, and what was not |
| [Changelog](CHANGELOG.md) | Version history |
| [Contributing](CONTRIBUTING.md) | Reporting problems and working on the code |

## What has been tested

| Tested | Result |
|---|---|
| Blender 5.3.0 on Windows 11 | 48 automated integration tests and 20 install checks pass |
| Blender 5.3.0 on Linux (CI, no display) | The same tests and checks pass on every push |
| A Mixamo character with ten Mixamo animations | Ten takes; every take matches its source file within 0.003 cm on all 65 bones |
| 3ds Max 2027, FBX plug-in 2020.3.9 | The import dialog lists every take by file name; an imported take stands upright, has its textures and moves exactly like its source clip |

Not tested yet: Blender versions older than 5.3, macOS and Linux desktops, Unity and Unreal imports, and real Character Creator, AccuRig or Cascadeur files. The automated tests use a synthetic character made by the test scripts; the Mixamo example was run by hand. The full account is in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Privacy

The add-on reads the FBX files you choose and writes the FBX you ask for. It makes no network requests and collects nothing. The **tiho.studio** button opens [https://tiho.studio/](https://tiho.studio/) in your browser, and only when you click it. See [SECURITY.md](SECURITY.md).

## License and credit

Free of charge, released under the [GNU General Public License v3.0 or later](LICENSE).

Made and maintained by [tiho.studio](https://tiho.studio/). Bug reports and requests: [GitHub issues](https://github.com/tiho-studio/All-In-One-Anims/issues).

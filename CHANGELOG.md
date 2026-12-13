# Changelog

**Game Character All in One**, a free Blender add-on by [tiho.studio](https://tiho.studio/).

## 2.1.1 - 2026-12-13

Two problems that showed only in 3ds Max, found while testing with a real Mixamo character. See [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md#3-3ds-max).

### Fixed

- **The character lay on its back in 3ds Max.** The merged FBX is now Z up, like 3ds Max. In a Y-up file, the keys every take writes on the armature object replaced the rotation 3ds Max adds to stand the file up.
- **No textures in 3ds Max.** Textures stored inside the character FBX (as Mixamo does) are now stored inside the merged FBX. Before, only their original paths were written, which pointed to folders that do not exist on your computer.

### Documentation

- Every tutorial picture now shows a real Mixamo character, David, with ten Mixamo animations, textured, in Blender and in 3ds Max. The synthetic box character of the tests is no longer shown.
- Animated pictures: all ten takes, the workflow in Blender and a take playing in 3ds Max.
- The full tutorial follows the Mixamo example from the download to 3ds Max, including skipped files made from Mixamo files.
- New scripts for the pictures: `scripts/render_takes.py` and `scripts/make_gifs.py`.

## 2.1.0 - 2026-12-12

The merge was rebuilt and, for the first time, tested in Blender. See [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

### Added

- **Check Files** button: checks every input without importing or exporting.
- **Results** section in the panel, with the reason for every skipped file, and **Copy Report**.
- The written FBX is read back and verified (take names and count, curves, lengths, skeleton, skin) before it replaces the output file.
- Clips saved in a pose other than the T-pose are rebuilt from their absolute bone transforms instead of playing back offset.
- Clips with a different frame rate are resampled and keep their length in seconds. They can be skipped instead.
- Files that cannot be used are detected before import: missing, empty, damaged, text-format FBX, no animation, more than one take.
- Skeleton check for bone names, parents, proportions, scale and up-axis.
- Confirmation before an existing output file is replaced.
- The output path is suggested from the character file.
- **Remove Missing and Empty Rows** for the animation list.
- A review scene, **All in One Result**, and a **Back to My Scene** button.
- Extension package with `blender_manifest.toml`, next to the standalone `.py`.
- Add-on preferences showing the tiho.studio credit.
- Integration tests, install tests, synthetic fixtures, build script and CI.
- Documentation with real screenshots: quick start, quick setup, quick tutorial, full tutorial, user manual, troubleshooting, technical documentation and test results.
- Offline HTML manual (`docs/manual/index.html`, and a single-file version for releases) built from the same pages.
- Issue and pull request templates, security policy and code of conduct.

### Changed

- The merge runs in a temporary scene. The open scene, its objects and Actions are no longer cleared or modified.
- The **+** button opens the multi-file browser. Adding an empty row moved to the **⌄** menu.
- A missing file is skipped and reported instead of stopping the whole export.
- The character's armature keeps its original name in the output. Version 2.0 renamed it to `GCAIO_Main_Armature`, which changed the root node of the exported skeleton.
- The standalone file is named `game_character_all_in_one.py` without a version, so updates replace it.
- Requires Blender 5.3, the version it was tested on.
- Licensed under GPL-3.0-or-later.

### Removed

- **Clear Scene Before Import**, **Delete Imported Animation Rigs**, **Export Character Objects Only**, **Force Start/End Keying**, **Keep Actions Saved**, **Bake Sampling Step** and **Print Log to Console**. Their safe behaviour is now built in. See [docs/INSTALLATION.md](docs/INSTALLATION.md#coming-from-version-200-or-201).

### Fixed

- A take could be exported with the wrong motion when its source file started in a pose.
- A failed or partial export could leave temporary skeletons and Actions in the file.
- Two files with the same name in different letter case could produce clashing take names.

## 2.0.1

Branding patch over 2.0.0: maintainer set to tiho.studio, website added to the metadata, clickable studio credit in the panel. Not run in Blender before release.

## 2.0.0

Explicit Action Slot assignment for Blender 4.4 and newer, export of NLA strips only, take names from file names, no global deletion of Actions, bone-name check, frame-rate check. Not run in Blender before release.

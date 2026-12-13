# Test results

**Game Character All in One** 2.1.0, by [tiho.studio](https://tiho.studio/).

Run on 12 December 2026, and run again the same day after the documentation was finished (same results; the add-on code did not change in between). The Mixamo example in section 7 was run on 13 December 2026 with the same add-on code. This page separates what was actually run from what was not.

## Summary

| Area | Result |
|---|---|
| Integration tests in Blender 5.3.0 | **46 of 46 passed** |
| Install, enable, disable, re-install, remove | **20 of 20 checks passed** |
| Take list in 3ds Max 2027 | **4 of 4 takes listed with the expected names** (synthetic file), **10 of 10** (Mixamo file) |
| A real Mixamo character with 10 Mixamo animations | **10 takes, each matching its source within 0.003 cm on all 65 bones** |
| Motion of an imported take in 3ds Max | **Mma Kick matches its source within 0.001 cm**; other clips differ by more than 70 cm |
| Click on the tiho.studio button | Reaches the system browser call with `https://tiho.studio/`; the browser launch itself was intercepted |
| Documentation screenshots | 13 Blender captures and 1 3ds Max capture, all genuine, taken after the last change to the add-on code |
| Offline HTML manual | Builds with every link, section anchor and image resolved; looked at in Microsoft Edge in light, dark and narrow layouts |

## Environment

| | |
|---|---|
| Operating system | Windows 11 |
| Blender | 5.3.0 (build 2026-11-10, hash 02f0899d78e3), bundled FBX add-on 5.15.0 |
| 3ds Max | 2027 (29.0.0.3590), FBX plug-in 2020.3.9 |
| Test assets | Synthetic eight-bone box character and clips made by `tests/fixtures.py` |

## Not tested

- **Blender 5.1 and 4.5 LTS.** Neither is installed on the test machine. The add-on declares Blender 5.3 as its minimum for that reason.
- **Real Character Creator, AccuRig and Cascadeur exports.** A real Mixamo character and real Mixamo clips were tested (section 7); files from those three tools were not. The fixtures imitate animation-only files that start in a pose, files with a mesh, mixed frame rates and mismatched skeletons, but files from those tools may differ in ways the fixtures do not cover.
- **Unity and Unreal Engine imports.** Unity is installed on the test machine but no import was run.
- **Every take inside 3ds Max.** One take (Mma Kick of the Mixamo file) was imported in 3ds Max and its motion compared with the source. The other takes were compared in Blender only.
- **macOS and Linux desktops.**
- **An actual browser opening.** See below.
- **Textures.** Material names and slots are checked by the automated tests. In the Mixamo example the textures showed in Blender's material preview after the merge; texture paths in 3ds Max were not checked.

## 1. Integration tests

Command:

```text
"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python tests/run_tests.py
```

Output (end):

```text
Ran 46 tests in 5.822s

BLENDER 5.3.0 | tests run: 46 | failures: 0 | errors: 0 | skipped: 0
```

How exported files are checked:

1. Blender's own FBX parser (`io_scene_fbx.parse_fbx`) lists the AnimStacks, bones and skin deformers of the written file.
2. The add-on's reader must report the same.
3. The file is imported into an empty Blender, each take is assigned to the armature, and the armature-space matrix of every bone is compared with the stored motion of the source clip (tolerance 0.002) on every frame that both share.
4. A take is also compared with a *different* clip and must *not* match, so one Action reused for every take cannot pass.

| Group | Test | What it shows |
|---|---|---|
| Takes | one_clip | One clip gives one take with the file's name and motion. |
| | four_clips_distinct_motion_and_durations | Four takes, each with its own length and motion; a take does not match another clip. |
| | twelve_clips | Twelve takes; neighbouring takes are distinguishable. |
| | root_motion_and_in_place | A travelling clip moves the root 1.5 m; an in-place clip does not move it. |
| | no_looping_or_extra_takes | A 24-frame clip gives a 24-frame take that starts at zero; no other take exists. |
| | skin_skeleton_and_material_preserved | Bones, hierarchy, vertex count, vertex groups, armature modifier and material name survive. |
| Names and paths | unicode_spaces_uppercase_extension | `Wave Ünïcode 走.fbx` and `SHOUT.FBX` work; output path with spaces and non-Latin characters. |
| | same_file_listed_twice_is_used_once | Same file by different spellings (case, `..`, quotes) gives one take. |
| | duplicate_stems_get_numbered_names | `Idle.fbx` in two folders gives `Idle` and `Idle_02`, each with its own motion. |
| | long_name_is_shortened_predictably | An 80-character name becomes a 63-character take name, with a warning. |
| | missing_files_are_skipped_and_reported | A missing file is skipped; the rest export. |
| | only_missing_files_fails_without_output | Nothing usable: failure, no file, no leftovers. |
| | output_must_not_be_an_input | Output equal to the character or a clip is refused; the input is unchanged. |
| | existing_output_needs_consent | Without consent the existing file is byte-for-byte unchanged; with consent it is replaced. |
| | bad_output_and_base_paths | Wrong extension, empty output, missing or unsuitable character file: clear errors. |
| | no_animations_listed | Empty list: clear error. |
| Incompatible input | unusable_files_are_skipped_with_reasons | No animation, two takes, ASCII, truncated, empty, not FBX: each skipped with its own reason. |
| | only_unusable_clips_fails_without_output | All clips unusable: failure, no file. |
| | incompatible_rigs_are_skipped | Different bone names, hierarchy, proportions and scale are each detected. |
| | incompatible_rigs_can_be_forced_with_warnings | With the check off they are merged and each gets a warning. |
| | clips_saved_in_another_rest_pose_are_rebuilt | Clips that start in a pose reproduce their source motion exactly, including root motion. |
| | held_pose_is_accepted_with_a_warning | A clip with keys but no motion is exported and flagged. |
| | clip_that_carries_a_mesh | An animation file that includes the mesh works. |
| Frame rates | mixed_rates_are_resampled | 30, 60 and 24 FPS clips: lengths in seconds and motion are kept. |
| | first_clip_sets_the_output_rate | A 60 FPS first clip gives a 60 FPS file; a 30 FPS clip keeps its length. |
| | mixed_rates_can_be_skipped | With **Skip**, the other-rate clip is left out and reported. |
| | resampling_a_clip_saved_in_another_rest_pose | Rebuild and resample together. |
| Scene safety | user_scene_objects_and_actions_are_untouched | Objects, Actions, frame and frame rate of the open scene are unchanged; none of it is in the file. |
| | user_scene_untouched_when_the_run_fails | Same after a failed run; no datablock is added. |
| | result_scene_for_review | Review scene has one track with one non-repeating strip per take; settings stay reachable; **Back to My Scene** works. |
| | no_result_scene_when_not_wanted | With the option off, no scene or datablock is left behind. |
| | repeated_runs_do_not_pile_up_data | Three runs in a row leave the same datablock counts. |
| | name_clash_with_user_object_is_reported | An existing object named `Armature` produces the warning. |
| Reader and validation | reader_matches_fixture_facts | Bones, parents, skin count, frame rate, takes and motion flags are read correctly. |
| | reader_agrees_with_blender_parser_on_every_fixture | Same takes, bones and skins as Blender's parser on every readable fixture. |
| | check_files_operator_reports_without_changing_anything | **Check Files** reports and creates nothing. |
| | report_is_stored_and_copied | Summary, output path and clipboard text. |
| List operators | add_many_files_folder_remove_clear | Multi-file add, folder add, no duplicates, remove, remove missing, clear. |
| | folder_import_skips_the_character_and_non_fbx | Folder add ignores the character file and other file types; `.FBX` is accepted. |
| | output_is_suggested_from_the_character | Output is suggested once and not overwritten afterwards. |
| Branding and UI | metadata | Author, website, names, tab and manifest fields. |
| | panel_credit_is_first_and_links_to_the_studio | The first thing the panel draws is the `tiho.studio` button with `https://tiho.studio/`; it is the only URL. |
| | preferences_show_the_credit | Same button in the add-on preferences. |
| | results_and_advanced_panels_draw | Problems are listed first; advanced settings are the documented six. |
| | nothing_opens_a_browser_or_the_network | No network modules in the source; a full export opens no browser. |
| | register_unregister_roundtrip | Clean unregister and register; a second copy refuses to load. |

## 2. Install checks

Commands:

```text
python scripts/build.py --blender "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
set BLENDER_USER_RESOURCES=<empty temporary folder>
"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python tests/test_install.py
```

Output (end):

```text
BLENDER 5.3.0 | install checks: 20 | failed: 0
```

Covered, for `game_character_all_in_one.py`: install from disk, metadata as Preferences reads it (author `tiho.studio`, website `https://tiho.studio/`), enable, sidebar tab name, operators callable, disable, enable again, install over the top, still one copy, remove. For `game_character_all_in_one-2.1.0.zip`: install as an extension, disable, enable, re-install, preferences available. Throughout: no browser was opened.

Note: Blender's own remove operator ends with an interface redraw that fails without a window. In background mode the test accepts that specific error and then confirms the add-on is gone.

## 3. 3ds Max

A merged file with four clips (`Idle`, `Jump`, `Run_InPlace`, `Walk_RootMotion`) was opened in the 3ds Max 2027 FBX import dialog, and the items of the **Animation Take** list were read from the dialog:

```text
take[0]=No animation
take[1]=Idle
take[2]=Jump
take[3]=Run_InPlace
take[4]=Walk_RootMotion
```

`No animation` is the dialog's own entry. The capture is [screenshots/14_3ds_max_animation_take_list.png](screenshots/14_3ds_max_animation_take_list.png). The dialog also reports 30 frames per second and `10 Elements, 1 Materials`.

A scripted import with `3dsmaxbatch.exe` succeeded as well: ten nodes were created and the default take arrived with 31 keys per bone over frames 0 to 30, which is the length of `Walk_RootMotion`, the take the dialog pre-selects. The FBX plug-in does not let a script choose the take, so the other takes were not imported in 3ds Max.

Reproduce the list with `scripts/max_list_takes.ps1`.

## 4. The tiho.studio button

In a real Blender window, with input simulated through Blender's `--enable-event-simulate` option, the mouse was moved onto the **tiho.studio** button in the panel and clicked. Python's `webbrowser.open` had been replaced by a recorder for that session.

```text
CALLS BEFORE CLICK []
CALLS AFTER CLICK ['https://tiho.studio/']
```

So: nothing is opened when the add-on loads or the panel is drawn, and one click asks the system to open exactly `https://tiho.studio/`. The final step, the browser actually appearing, was deliberately not executed during unattended testing and is therefore unverified.

## 5. Screenshots

All images in `docs/screenshots/` are real captures. Most Blender ones are cropped to the part of the window a step is about; nothing in them was drawn or edited. The Blender ones were made by `scripts/capture_screenshots.py`, which starts Blender with a fresh profile, installs the built add-on through the Preferences file browser, and drives the panel. Paths in them point to a temporary demo drive. Each image was looked at before being committed; none shows a personal path, account or private asset.

| Image | Shows |
|---|---|
| 01_preferences_install_from_disk | Preferences > Add-ons with the **Install from Disk...** entry |
| 02_select_addon_file | File browser with the add-on file selected |
| 03_addon_enabled_tiho_studio | The add-on enabled; maintainer and website are tiho.studio |
| 04_sidebar_panel | The empty panel in the sidebar |
| 05_select_animation_files | Four animation files selected in the file browser |
| 06_inputs_and_output | Character, animations and output filled in |
| 07_add_folder | The folder browser |
| 08_check_files | Result of **Check Files** |
| 09_export_result | Result of a successful export |
| 10_review_nla_takes | The four strips in the NLA editor |
| 11_skipped_files_report | Six skipped files with reasons |
| 12_confirm_overwrite | The question before replacing a file |
| 13_advanced_settings | Advanced Settings |
| 14_3ds_max_animation_take_list | 3ds Max FBX import dialog, take list open |

The Mixamo example in `docs/screenshots/mixamo/` (section 7):

| Image | Shows |
|---|---|
| 01_mixamo_download_settings | Mixamo's download dialog for an animation, cropped from the browser |
| 02_select_mixamo_animations | Ten Mixamo files selected in Blender's file browser |
| 03_panel_ready | The panel with the Mixamo character, ten clips and the output |
| 04_check_files | Result of **Check Files** |
| 05_merged_result | The merged character mid-kick and the Results panel |
| 06_review_nla_takes | Ten strips in the NLA editor |
| 07_3ds_max_take_list | The ten takes in the 3ds Max import dialog |
| 08_3ds_max_mma_kick | The Mma Kick take imported in 3ds Max, frame 22 (cropped and scaled down) |

The illustrations and historical captures that came with version 2.0.1 are not used.

## 6. Offline manual

`python scripts/build_docs.py` built `docs/manual/index.html` from the eleven Markdown pages. The build checks every link between pages, every section anchor and every image, and stops on any that is missing; none was. The standalone version with embedded screenshots was also built (about 3.8 MB).

The page was opened in Microsoft Edge (headless) and looked at in a light and a dark colour scheme and at a narrow, phone-like width. It was also printed to PDF without errors; the printed layout itself was not inspected. It was not tried in Firefox or Safari.

## 7. A real Mixamo character

Run by hand, not part of the automated tests, because the Mixamo files may not be redistributed.

**Files.** From mixamo.com, with the character David selected: the character as FBX Binary in T-pose (`Ch28_nonPBR.fbx`, 50 MB, renamed `David_Tpose.fbx`) and ten animations as FBX Binary, Without Skin, 30 FPS, no keyframe reduction: Breathing Idle, Dying, Hip Hop Dancing, Jump, Mma Kick, Punching, Reaction, Running, Walking, Waving.

**Merge in Blender 5.3.0**, once in the background and once in a real window for the screenshots. Both gave:

```text
Exported 10 take(s), skipped 0.
Verified the written file: 10 take(s), 65 bones, 6 skinned mesh(es), 30 FPS.
```

All ten clips were reported as saved in a different rest pose and rebuilt. That is how Mixamo stores animations downloaded without skin.

**Motion in Blender.** The merged file was imported into an empty Blender. Each take was compared with its own Mixamo file, also imported: the world position of every one of the 65 bones on every frame.

```text
Breathing Idle   299 frames  max bone error 0.002 cm
Dying            133 frames  max bone error 0.002 cm
Hip Hop Dancing  191 frames  max bone error 0.002 cm
Jump              29 frames  max bone error 0.001 cm
Mma Kick          49 frames  max bone error 0.003 cm
Punching          31 frames  max bone error 0.002 cm
Reaction          56 frames  max bone error 0.003 cm
Running           20 frames  max bone error 0.002 cm
Walking           32 frames  max bone error 0.001 cm
Waving            17 frames  max bone error 0.000 cm
```

**3ds Max 2027.** `scripts/max_list_takes.ps1` read the take list from the import dialog: `No animation`, then the ten take names in order. With `-Take "Mma Kick"` it chose that take in the dialog, imported the file (72 objects) and recorded the positions of the head, both hands and both feet on frames 0 to 120. The distances between those five bones were compared with the source `Mma Kick.fbx` in Blender:

```text
Mma Kick.fbx   best frame offset 0   max distance error 0.001 cm
Punching.fbx   best frame offset -2  max distance error 79.089 cm
Jump.fbx       best frame offset 2   max distance error 73.524 cm
```

So the take named Mma Kick in 3ds Max carries the Mma Kick motion, frame for frame. Distances were used because they do not depend on the axis and unit settings of the import; with the import settings on the test machine the character stood along the Y axis in 3ds Max.

Running the 3ds Max script changed one setting there: the FBX importer remembers the import mode the script sets (`Add`). During this work 3ds Max was also closed by force once, after a script error; at the next start it showed its *Startup Failure Detection* prompt, which was answered with **Continue Without Restore**, so no settings were reset.

## Continuous integration

`.github/workflows/tests.yml` downloads Blender 5.3.0 for Linux and runs the build and both test scripts on every push and pull request. It also checks that the offline manual is up to date and uploads the two add-on packages and the standalone manual as a workflow artifact. The first run, on the commit that added the documentation, passed with the same counts on Ubuntu without a display: 46 of 46 integration tests and 20 of 20 install checks. That covers Blender 5.3.0 on Linux in background mode only, not a Linux desktop session. The current status is on the repository's **Actions** page.

# Technical documentation

**Game Character All in One** 2.1.0, by [tiho.studio](https://tiho.studio/). This page is for developers.

## Layout

```text
addon/__init__.py            The whole add-on. The single source for both packages.
addon/blender_manifest.toml  Extension manifest (id, version, maintainer, website, license).
scripts/build.py             Builds dist/game_character_all_in_one.py and the extension ZIP.
scripts/capture_screenshots.py  Drives a real Blender window to make the documentation screenshots.
scripts/max_list_takes.ps1   Reads the take list from the 3ds Max FBX import dialog.
tests/fixtures.py            Generates the synthetic character and clips.
tests/run_tests.py           Integration tests (run inside Blender).
tests/test_install.py        Install, enable, disable, re-install, remove.
docs/                        User and developer documentation, screenshots.
```

The add-on is one file on purpose: the standalone `.py` that artists install is a plain copy of `addon/__init__.py`, so the two packages cannot drift apart. `scripts/build.py` refuses to build when `bl_info["version"]` and the manifest version differ.

## Sections of `addon/__init__.py`

| Section | Contents |
|---|---|
| Identity | Names, URL, tolerances. `STUDIO_NAME`, `STUDIO_URL`, `SIDEBAR_TAB` and `ADDON_LABEL` are the only place the branding is defined. |
| Minimal binary FBX reader | `read_fbx_info(path) -> FbxInfo`. No `bpy`. |
| Paths and names | `clean_path`, `path_key`, `take_name_from_path`, `unique_take_name`. |
| Report | `Report` collects lines, accepted and skipped clips; `store_report` copies it into scene properties for the panel. |
| Pre-flight checks | `preflight(settings, report)` checks every file and returns a `Job`. |
| Blender data helpers | Snapshots of `bpy.data`, import, rig comparison, retiming, rebake, NLA strip creation. |
| Merge and export | `run_merge` and its steps: `import_base_character`, `import_clip`, `export_fbx`, `verify_output`. |
| Properties, operators, UI, registration | Standard Blender classes, prefix `GC_AIO_`, operator ids `gcaio.*`. |

## The merge, step by step

`GC_AIO_OT_merge_export.execute` calls `run_merge(context, settings, report, overwrite)`:

1. **Pre-flight.** `preflight` resolves and de-duplicates paths (`path_key` = `normcase(realpath(...))`), reads every file with the built-in FBX reader and rejects what cannot work: missing or unreadable files, ASCII FBX, no keys, more than one keyed take, animated bones unknown to the character, output equal to an input, output exists without consent. No Blender data is touched.
2. **Isolation.** `remove_previous_result` deletes what an earlier run left (only datablocks tagged `gcaio_owned`). `snapshot_data` records the pointers of every datablock in `DATA_COLLECTIONS`. A new scene is created and made the window's scene, so Blender's import and export operators act on it and on nothing else.
3. **Character.** `import_scene.fbx(use_anim=False)`. The armature that deforms the most meshes is the main armature. Object names are left as imported, because the exporter writes them as FBX node names.
4. **Each clip** (`import_clip`): a per-clip snapshot, `import_scene.fbx(use_anim=True)`, then:
   - the source armature and its assigned Action and Action Slot are found;
   - `compare_rigs` returns *problems* (skip, or warn when the check is off), *notes* (warn) and *rest differences*;
   - the first accepted clip fixes the output frame rate (the importer sets the scene's `fps` and `fps_base` from the file);
   - if the rest pose differs, `rebake_action` rebuilds the clip (see below); otherwise the imported Action is kept and, if the frame rate differs, `retime_fcurves` scales its key times;
   - everything else that import created is removed with `remove_data_since`.
5. **NLA.** `add_take_strip` puts each Action on one track as a strip named after the take, `repeat = 1`, `extrapolation = 'NOTHING'`, `blend_type = 'REPLACE'`, with its Action Slot assigned explicitly. Strips are laid out one after another.
6. **Export** to `<output stem>.gcaio_tmp.fbx` with `bake_anim_use_nla_strips=True`, `bake_anim_use_all_actions=False`, one sample per frame and no simplification.
7. **Verification.** `verify_output` reads the temporary file with the FBX reader and compares take names, count, curve presence, durations, bone count and skin count with what was accepted.
8. **Commit.** `os.replace(temp, output)`. Then either the working scene becomes the review scene (its datablocks get the `gcaio_owned` tag) or everything created since the snapshot is removed.

A `finally` block removes the temporary file, restores the window's scene and deletes all new datablocks whenever the run did not both succeed and keep its result.

## Why NLA strips

Blender's FBX exporter (`io_scene_fbx/export_fbx_bin.py`, `fbx_animations`) has three animation modes. With `bake_anim_use_nla_strips` it mutes every strip, then un-mutes one at a time and bakes the scene over that strip's frame range into an AnimStack named after the strip, starting at time zero. With neither NLA strips nor all-actions it writes one scene-wide stack instead. Using NLA strips only, with exactly one strip per clip and no active Action, gives exactly one stack per clip and nothing else. The tests confirm this by parsing the output.

## Action Slots

Blender 4.4 introduced slotted Actions and Blender 5 removed the old `action.fcurves` API. The importer creates each Action with one slot named `Slot` and assigns it to the imported object. The add-on reads curves through `bpy_extras.anim_utils.action_get_channelbag_for_slot` and assigns the slot to the NLA strip explicitly (`strip.action_slot = slot`); a strip without a slot would evaluate nothing and export a rest-pose take.

## Clips saved in another rest pose (`rebake_action`)

An animation-only FBX has no bind pose (that information lives in skin clusters). Blender's importer then uses each bone's local transform as stored in the file, which is its pose on the frame the exporter wrote, as the rest pose. The imported Action's curves are relative to that rest pose. Assigned to the character, whose rest pose is the real T-pose, the same curves produce a different pose.

The armature-space pose matrices of the imported skeleton are nevertheless correct on every frame. `rebake_action` samples them once per output frame and solves for the character's pose channels:

```text
root bone:   basis = rest⁻¹ · M
child bone:  basis = (rest_parent⁻¹ · rest)⁻¹ · M_parent⁻¹ · M
```

where `M` is the sampled armature-space matrix of the bone, `M_parent` that of its parent and `rest` the character's rest matrices. `basis` is decomposed into location, quaternion (kept sign-continuous) and scale and written as linear keys. Sampling at `first + i / ratio` with `ratio = output fps / source fps` resamples in the same pass. Curves on the armature object itself are copied by evaluation.

This assumes default bone inheritance (rotation and scale inherited from the parent), which is what the FBX importer creates.

## Rig comparison (`compare_rigs`)

| Check | Kind | Tolerance |
|---|---|---|
| Animated bone missing on the character | problem | exact name |
| Different parent for a shared bone | problem | exact name |
| Armature object scale | problem | 1 % |
| Armature object rotation | problem | 1° |
| Distance to parent differs (proportions), two or more bones | problem | 1 % of the rig size |
| Distance to parent differs, one bone | note | same |
| Rest matrix differs | triggers rebake | 1° or 1 % of the rig size |

Bones with moving location curves are excluded from the proportion check, because their distance to the parent is animated.

## The FBX reader

`read_fbx_info` memory-maps the file and walks the binary node tree. It only descends into `GlobalSettings`, `Objects` and `Connections`, and inside `Objects` only reads `Model`, `Deformer`, `Geometry` (header only), `AnimationStack`, `AnimationLayer`, `AnimationCurveNode` and `AnimationCurve`. Array properties are decompressed only for `KeyTime` and `KeyValueFloat`, so mesh data is never read and large character files are cheap. Both the 32-bit (before FBX 7.5) and 64-bit node headers are handled.

It returns the frame rate (same `TimeMode` table as Blender's importer), the takes with their curve and key counts, duration, whether anything moves and which nodes are animated, the bones with their parents, and the number of skin deformers and meshes.

`tests/run_tests.py` compares it with Blender's own `io_scene_fbx.parse_fbx` on every fixture.

## Data safety

- User datablocks are never removed: deletion only ever targets pointers that were not in a snapshot taken by the same run, or datablocks carrying the `gcaio_owned` tag from an earlier run.
- A review scene to which the artist added untagged objects is kept and merely untagged.
- The add-on imports nothing from the network stack. The only URL is `STUDIO_URL`, passed to Blender's `wm.url_open` from a button.

## Settings storage

Settings are a `PropertyGroup` on the scene (`Scene.gcaio_settings`), saved with the `.blend`. The review scene points back to the scene it came from through `Scene.gcaio_source_scene`, and `get_settings(context)` follows that pointer, so the panel edits the same settings in both scenes. Property names `tpose_fbx`, `output_fbx`, `animations[].filepath` and `active_animation_index` are unchanged from version 2.0 so existing files keep their paths.

## Build

```text
python scripts/build.py --blender "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
```

writes `dist/game_character_all_in_one.py` and `dist/game_character_all_in_one-2.1.0.zip`. `dist/` is not committed.

## Tests

```text
blender -b --factory-startup --python tests/run_tests.py
blender -b --factory-startup --python tests/run_tests.py -- root_motion     (name filter)

set BLENDER_USER_RESOURCES=<empty temporary folder>
blender -b --factory-startup --python tests/test_install.py
```

`tests/fixtures.py` builds an eight-bone box character and about thirty clips, and writes `truth.json` with the armature-space matrix of every bone on every frame. The tests re-import each merged file and compare every take with the truth of its own source clip, and with the truth of a different clip to prove the takes are not copies of each other. Fixtures and outputs go to `tests/_fixtures/` and `tests/_output/`, which are not committed.

Results of the last full run are in [TEST_RESULTS.md](TEST_RESULTS.md).

## Releasing

1. Change the version in `bl_info` and in `blender_manifest.toml`, and add a section to `CHANGELOG.md`.
2. Run both test scripts. Both must pass.
3. Build, and attach the two files in `dist/` to a GitHub release.
4. If the interface changed, re-capture the screenshots with `scripts/capture_screenshots.py` and look at every image before committing.

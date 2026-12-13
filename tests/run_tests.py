# SPDX-License-Identifier: GPL-3.0-or-later
"""Integration tests for Game Character All in One. They run inside Blender:

    blender -b --factory-startup --python tests/run_tests.py

Optional arguments after ``--``: unittest name filters (``-k`` style substrings).

Exported files are checked three ways: Blender's own FBX parser
(io_scene_fbx.parse_fbx) lists the takes, the add-on's reader is cross-checked
against it, and the file is imported again so the pose of every bone in every
take can be compared with the motion of the clip it came from.
"""

import json
import os
import shutil
import sys
import unittest
import webbrowser

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

# Any attempt to open a browser during the tests is recorded, never executed.
BROWSER_CALLS = []
webbrowser.open = lambda *args, **kwargs: BROWSER_CALLS.append(args) or True

import addon  # noqa: E402
import fixtures  # noqa: E402
from io_scene_fbx import parse_fbx  # noqa: E402

FIX = fixtures.ensure_fixtures(os.path.join(HERE, "_fixtures"))
OUT = os.path.join(HERE, "_output")
with open(os.path.join(FIX, "truth.json"), encoding="utf-8") as _handle:
    TRUTH = json.load(_handle)["clips"]
BASE = os.path.join(FIX, "Character_Tpose.fbx")
POSE_TOLERANCE = 2e-3


def fix(relative):
    return os.path.join(FIX, *relative.split("/"))


def fresh_blender():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not hasattr(bpy.types, "GC_AIO_PT_main_panel"):
        addon.register()


def configure(clips, output, base=BASE, **options):
    settings = bpy.context.scene.gcaio_settings
    settings.tpose_fbx = base
    settings.output_fbx = output
    settings.animations.clear()
    for clip in clips:
        settings.animations.add().filepath = clip
    for key, value in options.items():
        setattr(settings, key, value)
    return settings


def merge(overwrite=True):
    """Run the export operator. Returns (succeeded, report)."""
    try:
        result = bpy.ops.gcaio.merge_export(overwrite=overwrite)
    except RuntimeError:
        result = {'CANCELLED'}
    return 'FINISHED' in result, addon.LAST_RESULT


def report_text(report):
    return "\n".join(text for _level, text in report.lines)


def parsed_fbx(path):
    """Take names, bone count and skin count according to Blender's FBX parser."""
    root, _version = parse_fbx.parse(path)
    objects = next(element for element in root.elems if element.id == b"Objects")
    takes, bones, skins = [], 0, 0
    for element in objects.elems:
        if element.id == b"AnimationStack":
            takes.append(element.props[1].split(b"\x00\x01")[0].decode("utf-8"))
        elif element.id == b"Model" and element.props[2] == b"LimbNode":
            bones += 1
        elif element.id == b"Deformer" and element.props[2] == b"Skin":
            skins += 1
    return takes, bones, skins


def reimport(path):
    """Import an exported file into an empty Blender. Returns (armature, {take: action})."""
    fresh_blender()
    bpy.ops.import_scene.fbx(filepath=path)
    armatures = [obj for obj in bpy.context.scene.objects if obj.type == 'ARMATURE']
    assert len(armatures) == 1, f"expected one armature, found {len(armatures)}"
    armature = armatures[0]
    prefix = armature.name + "|"
    actions = {action.name[len(prefix):]: action for action in bpy.data.actions
               if action.name.startswith(prefix)}
    return armature, actions


def pose_at(armature, action, frame):
    armature.animation_data.action = action
    armature.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    return {bone.name: bone.matrix.copy() for bone in armature.pose.bones}


def matrix_error(matrix, flat):
    other = Matrix([flat[0:4], flat[4:8], flat[8:12], flat[12:16]])
    return max(abs(matrix[row][col] - other[row][col]) for row in range(4) for col in range(4))


def take_error(armature, action, truth_key, output_fps):
    """Largest pose difference between an exported take and its source clip.

    Returns (error, compared sample count). Samples are taken wherever a source
    frame lands on a whole output frame.
    """
    truth = TRUTH[truth_key]
    worst, compared = 0.0, 0
    for step in range(truth["frames"] + 1):
        frame = step / truth["fps"] * output_fps
        if abs(frame - round(frame)) > 1e-6:
            continue
        pose = pose_at(armature, action, 1 + round(frame))
        for bone, samples in truth["bones"].items():
            worst = max(worst, matrix_error(pose[bone], samples[step]))
        compared += 1
    return worst, compared


class MergeTestCase(unittest.TestCase):
    def setUp(self):
        fresh_blender()
        self.out_dir = os.path.join(OUT, self.id().split(".")[-1])
        shutil.rmtree(self.out_dir, ignore_errors=True)
        os.makedirs(self.out_dir)
        self.output = os.path.join(self.out_dir, "Merged.fbx")

    def assert_takes(self, output, expected):
        takes, _bones, _skins = parsed_fbx(output)
        self.assertEqual(sorted(takes), sorted(expected))
        self.assertEqual(len(takes), len(set(takes)), "duplicate take names")
        # The add-on's own reader must agree with Blender's parser.
        info = addon.read_fbx_info(output)
        self.assertEqual(sorted(take.name for take in info.takes), sorted(expected))
        for take in info.takes:
            self.assertGreater(take.curve_count, 0, f"take {take.name} has no curves")

    def assert_motion(self, output, mapping, output_fps=30.0):
        """mapping: take name -> truth key. Every take must match its own source clip."""
        armature, actions = reimport(output)
        self.assertEqual(sorted(actions), sorted(mapping))
        for take, truth_key in mapping.items():
            error, compared = take_error(armature, actions[take], truth_key, output_fps)
            self.assertGreaterEqual(compared, 2, f"too few samples compared for {take}")
            self.assertLess(error, POSE_TOLERANCE, f"take {take} does not match {truth_key}")
        return armature, actions

    def assert_no_leftovers(self):
        self.assertFalse(os.path.exists(self.output + ".tmp"))
        leftovers = [name for name in os.listdir(self.out_dir) if "gcaio_tmp" in name]
        self.assertEqual(leftovers, [])
        self.assertNotIn(addon.WORK_SCENE_NAME, bpy.data.scenes)


class TestTakes(MergeTestCase):
    def test_one_clip(self):
        configure([fix("clips/Idle.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(report.status, "OK")
        self.assertEqual(len(report.accepted), 1)
        self.assertTrue(os.path.isfile(self.output))
        self.assert_takes(self.output, ["Idle"])
        self.assert_motion(self.output, {"Idle": "clips/Idle.fbx"})

    def test_four_clips_distinct_motion_and_durations(self):
        names = ["Idle", "Walk_RootMotion", "Run_InPlace", "Jump"]
        configure([fix(f"clips/{name}.fbx") for name in names], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assert_takes(self.output, names)
        for item in report.accepted:
            self.assertEqual(item["frames"], TRUTH[f"clips/{item['name']}.fbx"]["frames"])
        durations = {take.name: take.duration for take in addon.read_fbx_info(self.output).takes}
        for name in names:
            self.assertAlmostEqual(durations[name], TRUTH[f"clips/{name}.fbx"]["frames"] / 30.0, places=3)
        armature, actions = self.assert_motion(self.output, {n: f"clips/{n}.fbx" for n in names})
        # A take must not match another clip: guards against one Action reused for every take.
        error, _ = take_error(armature, actions["Idle"], "clips/Jump.fbx", 30.0)
        self.assertGreater(error, 0.05)

    def test_twelve_clips(self):
        names = [f"Clip_{index:02d}" for index in range(1, 13)]
        configure([fix(f"many/{name}.fbx") for name in names], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(len(report.accepted), 12)
        self.assert_takes(self.output, names)
        armature, actions = self.assert_motion(self.output, {n: f"many/{n}.fbx" for n in names})
        for first, second in zip(names, names[1:]):
            error, _ = take_error(armature, actions[first], f"many/{second}.fbx", 30.0)
            self.assertGreater(error, 0.01, f"{first} is indistinguishable from {second}")

    def test_root_motion_and_in_place(self):
        configure([fix("clips/Walk_RootMotion.fbx"), fix("clips/Run_InPlace.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        armature, actions = self.assert_motion(self.output, {
            "Walk_RootMotion": "clips/Walk_RootMotion.fbx", "Run_InPlace": "clips/Run_InPlace.fbx"})
        start = pose_at(armature, actions["Walk_RootMotion"], 1)["Root"].to_translation()
        end = pose_at(armature, actions["Walk_RootMotion"], 31)["Root"].to_translation()
        self.assertAlmostEqual((end - start).length, 1.5, places=2)
        start = pose_at(armature, actions["Run_InPlace"], 1)["Root"].to_translation()
        end = pose_at(armature, actions["Run_InPlace"], 21)["Root"].to_translation()
        self.assertLess((end - start).length, 1e-4)

    def test_no_looping_or_extra_takes(self):
        """The take ends where the clip ends: no repeat, no scene-wide or T-pose take."""
        configure([fix("clips/Jump.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        info = addon.read_fbx_info(self.output)
        self.assertEqual(len(info.takes), 1)
        self.assertTrue(info.takes[0].has_motion)
        self.assertAlmostEqual(info.takes[0].duration, 24 / 30.0, places=3)
        _armature, actions = reimport(self.output)
        self.assertEqual([round(value) for value in actions["Jump"].frame_range], [1, 25])

    def test_skin_skeleton_and_material_preserved(self):
        configure([fix("clips/Idle.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        _takes, bones, skins = parsed_fbx(self.output)
        self.assertEqual(bones, len(fixtures.BONE_NAMES))
        self.assertEqual(skins, 1)
        armature, _actions = reimport(self.output)
        self.assertEqual(armature.name, "Armature")
        self.assertEqual(sorted(bone.name for bone in armature.data.bones), sorted(fixtures.BONE_NAMES))
        for name, _head, _tail, parent in fixtures.BONES:
            bone = armature.data.bones[name]
            self.assertEqual(bone.parent.name if bone.parent else None, parent)
        armatures = [obj for obj in bpy.context.scene.objects if obj.type == 'ARMATURE']
        meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
        self.assertEqual((len(armatures), len(meshes)), (1, 1))
        body = meshes[0]
        self.assertEqual(len(body.data.vertices), 8 * len(fixtures.BONES))
        self.assertEqual(sorted(group.name for group in body.vertex_groups), sorted(fixtures.BONE_NAMES))
        self.assertTrue(any(mod.type == 'ARMATURE' and mod.object == armature for mod in body.modifiers))
        self.assertEqual([slot.material.name for slot in body.material_slots], ["Skin_Mat"])


    def test_output_is_z_up(self):
        """The merged FBX is Z up, like 3ds Max. Every take keys the armature object; in a
        Y-up file those keys would replace the rotation 3ds Max adds to stand the file up."""
        from io_scene_fbx import parse_fbx
        configure([fix("clips/Idle.fbx"), fix("clips/Walk_RootMotion.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        root, _version = parse_fbx.parse(self.output)
        settings = next(e for e in root.elems if e.id == b"GlobalSettings")
        values = {p.props[0]: p.props[4] for p in next(e for e in settings.elems if e.id == b"Properties70").elems
                  if p.props[0] in (b"UpAxis", b"UpAxisSign", b"FrontAxis", b"FrontAxisSign")}
        self.assertEqual(values[b"UpAxis"], 2)
        self.assertEqual(values[b"UpAxisSign"], 1)
        self.assert_motion(self.output, {"Idle": "clips/Idle.fbx", "Walk_RootMotion": "clips/Walk_RootMotion.fbx"})

    def test_embedded_texture_carried_into_output(self):
        """A texture stored inside the character FBX is stored inside the merged FBX too,
        so other programs show it without looking for the original texture file."""
        with open(fix("Character_Tpose.fbx"), "rb") as handle:
            self.assertTrue(b"\x89PNG" in handle.read(), "the fixture character should embed its texture")
        configure([fix("clips/Idle.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        with open(self.output, "rb") as handle:
            self.assertTrue(b"\x89PNG" in handle.read(), "the merged FBX does not contain the texture")
        self.assertEqual(os.listdir(os.path.dirname(self.output)), ["Merged.fbx"])
        reimport(self.output)
        images = [image for image in bpy.data.images if image.name.startswith(fixtures.TEXTURE_NAME)]
        self.assertTrue(images)
        self.assertTrue(all(image.packed_file is not None for image in images))


class TestNamesAndPaths(MergeTestCase):
    def test_unicode_spaces_uppercase_extension(self):
        clips = [fix("special/Wave Ünïcode 走.fbx"), fix("special/SHOUT.FBX")]
        output = os.path.join(self.out_dir, "Mergé output 出力.fbx")
        configure(clips, output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assert_takes(output, ["Wave Ünïcode 走", "SHOUT"])
        self.assert_motion(output, {"Wave Ünïcode 走": "special/Wave Ünïcode 走.fbx",
                                    "SHOUT": "special/SHOUT.FBX"})

    def test_same_file_listed_twice_is_used_once(self):
        path = fix("clips/Idle.fbx")
        relative = os.path.join(os.path.dirname(path), "..", "clips", "Idle.fbx")
        configure([path, path.upper() if os.name == "nt" else path, relative, '"' + path + '"'],
                  self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(len(report.accepted), 1)
        self.assert_takes(self.output, ["Idle"])
        self.assertIn("Listed twice", report_text(report))

    def test_duplicate_stems_get_numbered_names(self):
        configure([fix("clips/Idle.fbx"), fix("dupA/Idle.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(report.status, "WARNING")
        self.assert_takes(self.output, ["Idle", "Idle_02"])
        self.assert_motion(self.output, {"Idle": "clips/Idle.fbx", "Idle_02": "dupA/Idle.fbx"})

    def test_long_name_is_shortened_predictably(self):
        long_stem = "A" * 80
        source = os.path.join(self.out_dir, long_stem + ".fbx")
        shutil.copyfile(fix("clips/Idle.fbx"), source)
        configure([source], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assert_takes(self.output, ["A" * 63])
        self.assertEqual(report.status, "WARNING")

    def test_missing_files_are_skipped_and_reported(self):
        missing = os.path.join(FIX, "clips", "DoesNotExist.fbx")
        configure([fix("clips/Idle.fbx"), missing], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(report.status, "WARNING")
        self.assertEqual([item["source"] for item in report.skipped], [missing])
        self.assert_takes(self.output, ["Idle"])

    def test_only_missing_files_fails_without_output(self):
        configure([os.path.join(FIX, "nope.fbx")], self.output)
        succeeded, report = merge()
        self.assertFalse(succeeded)
        self.assertEqual(report.status, "FAILED")
        self.assertFalse(os.path.exists(self.output))
        self.assert_no_leftovers()

    def test_output_must_not_be_an_input(self):
        for output in (BASE, fix("clips/Idle.fbx")):
            fresh_blender()
            size = os.path.getsize(output)
            configure([fix("clips/Idle.fbx")], output)
            succeeded, report = merge(overwrite=True)
            self.assertFalse(succeeded)
            self.assertIn("overwrite one of the input files", report_text(report))
            self.assertEqual(os.path.getsize(output), size)

    def test_existing_output_needs_consent(self):
        with open(self.output, "wb") as handle:
            handle.write(b"keep me")
        configure([fix("clips/Idle.fbx")], self.output)
        succeeded, report = merge(overwrite=False)
        self.assertFalse(succeeded)
        self.assertIn("already exists", report_text(report))
        with open(self.output, "rb") as handle:
            self.assertEqual(handle.read(), b"keep me")
        succeeded, report = merge(overwrite=True)
        self.assertTrue(succeeded, report_text(report))
        self.assert_takes(self.output, ["Idle"])

    def test_bad_output_and_base_paths(self):
        cases = (
            dict(output=os.path.join(self.out_dir, "Merged.obj"), expect="must end in .fbx"),
            dict(output="", expect="Choose where to save"),
            dict(base=os.path.join(FIX, "missing_character.fbx"), expect="Character FBX not found"),
            dict(base="", expect="Choose the skinned T-pose"),
            dict(base=fix("clips/Idle.fbx"), expect="no skinned mesh"),
            dict(base=fix("bad/Ascii.fbx"), expect="ASCII"),
        )
        for case in cases:
            fresh_blender()
            configure([fix("clips/Jump.fbx")], case.get("output", self.output), base=case.get("base", BASE))
            succeeded, report = merge()
            self.assertFalse(succeeded, case)
            self.assertIn(case["expect"], report_text(report))
            self.assert_no_leftovers()

    def test_no_animations_listed(self):
        configure([], self.output)
        succeeded, report = merge()
        self.assertFalse(succeeded)
        self.assertIn("Add at least one animation FBX", report_text(report))


class TestIncompatibleInput(MergeTestCase):
    def skipped_reason(self, report, name):
        for item in report.skipped:
            if os.path.basename(item["source"]) == name:
                return item["reason"]
        self.fail(f"{name} was not skipped: {report_text(report)}")

    def test_unusable_files_are_skipped_with_reasons(self):
        bad = ["NoAnim", "TwoTakes", "Ascii", "Truncated", "Empty", "NotFbx"]
        configure([fix("clips/Idle.fbx")] + [fix(f"bad/{name}.fbx") for name in bad], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(len(report.accepted), 1)
        self.assertEqual(len(report.skipped), len(bad))
        self.assertIn("no animation keys", self.skipped_reason(report, "NoAnim.fbx"))
        self.assertIn("2 takes", self.skipped_reason(report, "TwoTakes.fbx"))
        self.assertIn("ASCII", self.skipped_reason(report, "Ascii.fbx"))
        self.assertIn("truncated or corrupt", self.skipped_reason(report, "Truncated.fbx"))
        self.assertIn("empty", self.skipped_reason(report, "Empty.fbx"))
        self.assertIn("not an FBX", self.skipped_reason(report, "NotFbx.fbx"))
        self.assert_takes(self.output, ["Idle"])

    def test_only_unusable_clips_fails_without_output(self):
        configure([fix("bad/NoAnim.fbx"), fix("bad/BadScale.fbx")], self.output)
        succeeded, report = merge()
        self.assertFalse(succeeded)
        self.assertEqual(report.status, "FAILED")
        self.assertFalse(os.path.exists(self.output))
        self.assert_no_leftovers()

    def test_incompatible_rigs_are_skipped(self):
        bad = ["BadNames", "BadHierarchy", "BadProportions", "BadScale"]
        configure([fix("clips/Idle.fbx")] + [fix(f"bad/{name}.fbx") for name in bad], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual([item["name"] for item in report.accepted], ["Idle"])
        self.assertIn("do not exist on the character", self.skipped_reason(report, "BadNames.fbx"))
        self.assertIn("different parent", self.skipped_reason(report, "BadHierarchy.fbx"))
        self.assertIn("proportions differ", self.skipped_reason(report, "BadProportions.fbx"))
        self.assertIn("scale differs", self.skipped_reason(report, "BadScale.fbx"))
        self.assert_takes(self.output, ["Idle"])

    def test_incompatible_rigs_can_be_forced_with_warnings(self):
        bad = ["BadProportions", "BadNames", "BadHierarchy", "BadScale"]
        configure([fix(f"bad/{name}.fbx") for name in bad], self.output, strict_rig_check=False)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(report.status, "WARNING")
        self.assertEqual(report_text(report).count("The motion may be wrong"), 4)
        self.assert_takes(self.output, bad)

    def test_clips_saved_in_another_rest_pose_are_rebuilt(self):
        """Animation-only files that start in a pose import with that pose as rest pose."""
        clips = {"StartsPosed": "special/StartsPosed.fbx", "HeldPose": "special/HeldPose.fbx",
                 "BadRest": "bad/BadRest.fbx", "Sitting": "special/Sitting.fbx", "Idle": "clips/Idle.fbx"}
        configure([fix(path) for path in clips.values()], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(len(report.accepted), 5)
        self.assertEqual(report_text(report).count("the motion was rebuilt"), 4)
        self.assertIn("Sitting.fbx: 'Hips' stays at a different distance", report_text(report))
        for item in report.accepted:
            self.assertEqual(item["frames"], TRUTH[clips[item["name"]]]["frames"])
        armature, actions = self.assert_motion(self.output, clips)
        start = pose_at(armature, actions["StartsPosed"], 1)["Root"].to_translation()
        end = pose_at(armature, actions["StartsPosed"], 31)["Root"].to_translation()
        self.assertAlmostEqual((end - start).length, 1.0, places=2)

    def test_held_pose_is_accepted_with_a_warning(self):
        configure([fix("special/HeldPose.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertIn("nothing moves", report_text(report))
        self.assert_motion(self.output, {"HeldPose": "special/HeldPose.fbx"})

    def test_clip_that_carries_a_mesh(self):
        configure([fix("special/WithMesh.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        _takes, bones, skins = parsed_fbx(self.output)
        self.assertEqual((bones, skins), (len(fixtures.BONE_NAMES), 1))
        self.assert_motion(self.output, {"WithMesh": "special/WithMesh.fbx"})


class TestFrameRates(MergeTestCase):
    def test_mixed_rates_are_resampled(self):
        configure([fix("clips/Idle.fbx"), fix("fps/Fast_60fps.fbx"), fix("fps/Film_24fps.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(report.status, "WARNING")
        self.assertIn("resampled from 60 to 30 FPS", report_text(report))
        info = addon.read_fbx_info(self.output)
        self.assertAlmostEqual(info.fps, 30.0)
        durations = {take.name: take.duration for take in info.takes}
        self.assertAlmostEqual(durations["Idle"], 40 / 30, places=3)
        self.assertAlmostEqual(durations["Fast_60fps"], 1.0, places=3)
        self.assertAlmostEqual(durations["Film_24fps"], 1.0, places=3)
        self.assert_motion(self.output, {"Idle": "clips/Idle.fbx", "Fast_60fps": "fps/Fast_60fps.fbx",
                                         "Film_24fps": "fps/Film_24fps.fbx"})

    def test_resampling_a_clip_saved_in_another_rest_pose(self):
        configure([fix("clips/Idle.fbx"), fix("fps/Posed_60fps.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertIn("the motion was rebuilt", report_text(report))
        durations = {take.name: take.duration for take in addon.read_fbx_info(self.output).takes}
        self.assertAlmostEqual(durations["Posed_60fps"], 1.0, places=3)
        self.assert_motion(self.output, {"Idle": "clips/Idle.fbx", "Posed_60fps": "fps/Posed_60fps.fbx"})

    def test_first_clip_sets_the_output_rate(self):
        configure([fix("fps/Fast_60fps.fbx"), fix("clips/Jump.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        info = addon.read_fbx_info(self.output)
        self.assertAlmostEqual(info.fps, 60.0)
        durations = {take.name: take.duration for take in info.takes}
        self.assertAlmostEqual(durations["Jump"], 24 / 30, places=3)
        self.assert_motion(self.output, {"Fast_60fps": "fps/Fast_60fps.fbx", "Jump": "clips/Jump.fbx"},
                           output_fps=60.0)

    def test_mixed_rates_can_be_skipped(self):
        configure([fix("clips/Idle.fbx"), fix("fps/Fast_60fps.fbx")], self.output, fps_policy='SKIP')
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual([item["name"] for item in report.accepted], ["Idle"])
        self.assertIn("frame rate is 60 FPS", report.skipped[0]["reason"])
        self.assert_takes(self.output, ["Idle"])


class TestSceneSafety(MergeTestCase):
    def make_user_scene(self):
        scene = bpy.context.scene
        mesh = bpy.data.meshes.new("UserMesh")
        mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
        cube = bpy.data.objects.new("UserObject", mesh)
        scene.collection.objects.link(cube)
        cube.location = (3.0, 0.0, 0.0)
        cube.keyframe_insert("location", frame=1)
        cube.location = (5.0, 0.0, 0.0)
        cube.keyframe_insert("location", frame=20)
        cube.animation_data.action.name = "UserAction"
        scene.frame_set(1)
        rig = bpy.data.objects.new("UserRig", bpy.data.armatures.new("UserRigData"))
        scene.collection.objects.link(rig)
        loose = bpy.data.actions.new("LooseAction")
        loose.use_fake_user = True
        return scene

    def user_state(self, scene):
        return {
            "objects": sorted(obj.name for obj in scene.objects),
            "actions": sorted(a.name for a in bpy.data.actions if not a.get(addon.OWNED_TAG)),
            "cube_action": bpy.data.objects["UserObject"].animation_data.action.name,
            "cube_location": tuple(bpy.data.objects["UserObject"].location),
            "frame": scene.frame_current,
            "fps": scene.render.fps,
        }

    def test_user_scene_objects_and_actions_are_untouched(self):
        scene = self.make_user_scene()
        scene.render.fps = 25
        before = self.user_state(scene)
        configure([fix("clips/Idle.fbx"), fix("fps/Fast_60fps.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(self.user_state(scene), before)
        # Nothing of the user's scene leaks into the file.
        takes, bones, skins = parsed_fbx(self.output)
        self.assertEqual(sorted(takes), ["Fast_60fps", "Idle"])
        self.assertEqual((bones, skins), (len(fixtures.BONE_NAMES), 1))
        root, _version = parse_fbx.parse(self.output)
        objects = next(element for element in root.elems if element.id == b"Objects")
        models = [e.props[1].split(b"\x00\x01")[0].decode() for e in objects.elems if e.id == b"Model"]
        self.assertNotIn("UserObject", models)
        self.assertNotIn("UserRig", models)

    def test_user_scene_untouched_when_the_run_fails(self):
        scene = self.make_user_scene()
        before = self.user_state(scene)
        counts = {name: len(getattr(bpy.data, name)) for name in addon.DATA_COLLECTIONS}
        configure([fix("bad/BadScale.fbx")], self.output)
        succeeded, _report = merge()
        self.assertFalse(succeeded)
        self.assertEqual(self.user_state(scene), before)
        self.assertEqual({name: len(getattr(bpy.data, name)) for name in addon.DATA_COLLECTIONS}, counts)
        self.assertEqual(len(bpy.data.scenes), 1)
        self.assertEqual(bpy.context.window.scene, scene)
        self.assert_no_leftovers()

    def test_result_scene_for_review(self):
        scene = bpy.context.scene
        configure([fix("clips/Idle.fbx"), fix("clips/Jump.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        result = bpy.context.window.scene
        self.assertEqual(result.name, addon.RESULT_SCENE_NAME)
        self.assertEqual(result.gcaio_source_scene, scene)
        self.assertEqual(len(scene.objects), 0)
        armature = next(obj for obj in result.objects if obj.type == 'ARMATURE')
        tracks = armature.animation_data.nla_tracks
        self.assertEqual([track.name for track in tracks], [addon.NLA_TRACK_NAME])
        strips = list(tracks[0].strips)
        self.assertEqual([strip.name for strip in strips], ["Idle", "Jump"])
        for strip in strips:
            self.assertEqual(strip.repeat, 1.0)
            self.assertEqual(strip.extrapolation, 'NOTHING')
            self.assertFalse(strip.mute)
            self.assertIsNotNone(strip.action_slot)
        self.assertLess(strips[0].frame_end, strips[1].frame_start)
        self.assertIsNone(armature.animation_data.action)
        # The panel keeps showing the settings of the scene the artist came from.
        self.assertEqual(addon.get_settings(bpy.context), scene.gcaio_settings)
        bpy.ops.gcaio.back_to_scene()
        self.assertEqual(bpy.context.window.scene, scene)

    def test_no_result_scene_when_not_wanted(self):
        scene = bpy.context.scene
        counts = {name: len(getattr(bpy.data, name)) for name in addon.DATA_COLLECTIONS}
        configure([fix("clips/Idle.fbx")], self.output, keep_result_scene=False)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertEqual(len(bpy.data.scenes), 1)
        self.assertEqual(bpy.context.window.scene, scene)
        self.assertEqual({name: len(getattr(bpy.data, name)) for name in addon.DATA_COLLECTIONS}, counts)
        self.assert_takes(self.output, ["Idle"])

    def test_repeated_runs_do_not_pile_up_data(self):
        self.make_user_scene()
        configure([fix("clips/Idle.fbx"), fix("clips/Jump.fbx")], self.output)
        snapshots = []
        for _run in range(3):
            succeeded, report = merge()
            self.assertTrue(succeeded, report_text(report))
            self.assert_takes(self.output, ["Idle", "Jump"])
            counts = {name: len(getattr(bpy.data, name)) for name in addon.DATA_COLLECTIONS}
            counts["scenes"] = len(bpy.data.scenes)
            snapshots.append(counts)
        self.assertEqual(snapshots[0], snapshots[1])
        self.assertEqual(snapshots[1], snapshots[2])
        self.assert_motion(self.output, {"Idle": "clips/Idle.fbx", "Jump": "clips/Jump.fbx"})

    def test_name_clash_with_user_object_is_reported(self):
        scene = bpy.context.scene
        scene.collection.objects.link(bpy.data.objects.new("Armature", bpy.data.armatures.new("Mine")))
        configure([fix("clips/Idle.fbx")], self.output)
        succeeded, report = merge()
        self.assertTrue(succeeded, report_text(report))
        self.assertIn("already exists in this .blend", report_text(report))
        self.assertIn("Armature", scene.objects)


class TestReaderAndValidation(MergeTestCase):
    def test_reader_matches_fixture_facts(self):
        info = addon.read_fbx_info(BASE)
        self.assertEqual(sorted(info.bones), sorted(fixtures.BONE_NAMES))
        self.assertEqual(info.bones["Arm_L"], "Spine")
        self.assertIsNone(info.bones["Root"])
        self.assertEqual((info.skin_count, info.mesh_count, len(info.keyed_takes)), (1, 1, 0))
        info = addon.read_fbx_info(fix("fps/Fast_60fps.fbx"))
        self.assertAlmostEqual(info.fps, 60.0)
        self.assertEqual(len(info.keyed_takes), 1)
        self.assertTrue(info.keyed_takes[0].has_motion)
        self.assertIn("Spine", info.keyed_takes[0].animated_nodes)
        self.assertEqual(len(addon.read_fbx_info(fix("bad/TwoTakes.fbx")).keyed_takes), 2)
        self.assertFalse(addon.read_fbx_info(fix("special/HeldPose.fbx")).keyed_takes[0].has_motion)

    def test_reader_agrees_with_blender_parser_on_every_fixture(self):
        checked = 0
        for folder, _dirs, files in os.walk(FIX):
            for name in files:
                path = os.path.join(folder, name)
                if not name.lower().endswith(".fbx"):
                    continue
                try:
                    info = addon.read_fbx_info(path)
                except addon.FbxReadError:
                    continue
                takes, bones, skins = parsed_fbx(path)
                self.assertEqual(sorted(take.name for take in info.takes), sorted(takes), path)
                self.assertEqual((len(info.bones), info.skin_count), (bones, skins), path)
                checked += 1
        self.assertGreaterEqual(checked, 25)

    def test_check_files_operator_reports_without_changing_anything(self):
        configure([fix("clips/Idle.fbx"), fix("bad/NoAnim.fbx"), fix("clips/Missing.fbx")], self.output)
        counts = {name: len(getattr(bpy.data, name)) for name in addon.DATA_COLLECTIONS}
        self.assertEqual(bpy.ops.gcaio.validate(), {'FINISHED'})
        settings = bpy.context.scene.gcaio_settings
        self.assertEqual(settings.report_status, "WARNING")
        text = "\n".join(line.text for line in settings.report_lines)
        self.assertIn("Idle.fbx: 1.33 s at 30 FPS, take 'Idle'", text)
        self.assertIn("SKIPPED NoAnim.fbx", text)
        self.assertIn("SKIPPED Missing.fbx", text)
        self.assertFalse(os.path.exists(self.output))
        self.assertEqual({name: len(getattr(bpy.data, name)) for name in addon.DATA_COLLECTIONS}, counts)

    def test_report_is_stored_and_copied(self):
        configure([fix("clips/Idle.fbx"), fix("bad/NoAnim.fbx")], self.output)
        succeeded, _report = merge()
        self.assertTrue(succeeded)
        settings = addon.get_settings(bpy.context)
        self.assertEqual(settings.report_summary, "Exported 1 take(s), skipped 1.")
        self.assertEqual(settings.report_output, self.output)
        bpy.ops.gcaio.copy_report()
        clipboard = bpy.context.window_manager.clipboard
        if clipboard:  # No clipboard on headless systems.
            self.assertIn("tiho.studio", clipboard)
            self.assertIn("Take 'Idle'", clipboard)


class TestListOperators(MergeTestCase):
    def test_add_many_files_folder_remove_clear(self):
        settings = bpy.context.scene.gcaio_settings
        many = os.path.join(FIX, "many")
        names = sorted(os.listdir(many))
        result = bpy.ops.gcaio.add_animation(directory=many, files=[{"name": name} for name in names[:5]])
        self.assertEqual(result, {'FINISHED'})
        self.assertEqual(len(settings.animations), 5)
        # Adding the same files again, and the whole folder, never duplicates rows.
        bpy.ops.gcaio.add_animation(directory=many, files=[{"name": name} for name in names[:5]])
        self.assertEqual(len(settings.animations), 5)
        bpy.ops.gcaio.add_folder(directory=many)
        self.assertEqual([os.path.basename(item.filepath) for item in settings.animations], names)
        settings.active_animation_index = 0
        bpy.ops.gcaio.remove_animation()
        self.assertEqual(len(settings.animations), 11)
        bpy.ops.gcaio.add_empty_slot()
        settings.animations[-1].filepath = os.path.join(many, "gone.fbx")
        bpy.ops.gcaio.add_empty_slot()
        self.assertEqual(len(settings.animations), 13)
        bpy.ops.gcaio.remove_missing()
        self.assertEqual(len(settings.animations), 11)
        bpy.ops.gcaio.clear_animations()
        self.assertEqual(len(settings.animations), 0)

    def test_folder_import_skips_the_character_and_non_fbx(self):
        folder = os.path.join(self.out_dir, "mixed folder")
        os.makedirs(folder)
        shutil.copyfile(BASE, os.path.join(folder, "Character_Tpose.fbx"))
        shutil.copyfile(fix("clips/Idle.fbx"), os.path.join(folder, "Idle.fbx"))
        shutil.copyfile(fix("clips/Jump.fbx"), os.path.join(folder, "JUMP.FBX"))
        with open(os.path.join(folder, "notes.txt"), "w") as handle:
            handle.write("not an fbx")
        settings = bpy.context.scene.gcaio_settings
        settings.tpose_fbx = os.path.join(folder, "Character_Tpose.fbx")
        bpy.ops.gcaio.add_folder(directory=folder)
        self.assertEqual(sorted(os.path.basename(item.filepath) for item in settings.animations),
                         ["Idle.fbx", "JUMP.FBX"])

    def test_output_is_suggested_from_the_character(self):
        settings = bpy.context.scene.gcaio_settings
        settings.tpose_fbx = BASE
        self.assertEqual(settings.output_fbx, os.path.splitext(BASE)[0] + "_All_Animations.fbx")
        settings.output_fbx = self.output
        settings.tpose_fbx = fix("clips/Idle.fbx")
        self.assertEqual(settings.output_fbx, self.output)


class _Recorder:
    """Stands in for a UILayout and records what the panel draws."""

    def __init__(self, log):
        self.log = log

    def operator(self, idname, **kwargs):
        entry = {"operator": idname, "text": kwargs.get("text"), "props": {}}
        self.log.append(entry)

        class Props:
            def __setattr__(_self, name, value):
                entry["props"][name] = value
        return Props()

    def label(self, **kwargs):
        self.log.append({"label": kwargs.get("text", "")})

    def prop(self, _data, name, **_kwargs):
        self.log.append({"prop": name})

    def menu(self, idname, **_kwargs):
        self.log.append({"menu": idname})

    def template_list(self, *args, **_kwargs):
        self.log.append({"list": args[0]})

    def separator(self, **_kwargs):
        pass

    def __getattr__(self, _name):  # row(), column(), box(), split()...
        return lambda *args, **kwargs: self

    def __setattr__(self, name, value):
        if name == "log":
            object.__setattr__(self, name, value)


class TestBrandingAndUi(MergeTestCase):
    def draw(self, panel_class):
        log = []

        class Fake:
            layout = _Recorder(log)
        panel_class.draw(Fake(), bpy.context)
        return log

    def test_metadata(self):
        self.assertEqual(addon.bl_info["author"], "tiho.studio")
        self.assertEqual(addon.bl_info["doc_url"], "https://tiho.studio/")
        self.assertEqual(addon.bl_info["name"], "Game Character All in One")
        self.assertEqual(addon.GC_AIO_PT_main_panel.bl_category, "All in One FBX Character")
        self.assertEqual(addon.GC_AIO_PT_main_panel.bl_label, "Game Character All in One")
        with open(os.path.join(ROOT, "addon", "blender_manifest.toml"), encoding="utf-8") as handle:
            manifest = handle.read()
        self.assertIn('maintainer = "tiho.studio"', manifest)
        self.assertIn('website = "https://tiho.studio/"', manifest)
        self.assertIn(f'version = "{addon.ADDON_VERSION}"', manifest)

    def test_panel_credit_is_first_and_links_to_the_studio(self):
        log = self.draw(addon.GC_AIO_PT_main_panel)
        self.assertEqual(log[0], {"operator": "wm.url_open", "text": "tiho.studio",
                                  "props": {"url": "https://tiho.studio/"}})
        urls = [entry["props"].get("url") for entry in log if entry.get("operator") == "wm.url_open"]
        self.assertEqual(urls, ["https://tiho.studio/"])
        operators = [entry["operator"] for entry in log if "operator" in entry]
        for expected in ("gcaio.add_animation", "gcaio.add_folder", "gcaio.remove_animation",
                         "gcaio.validate", "gcaio.merge_export"):
            self.assertIn(expected, operators)
        self.assertEqual([entry["prop"] for entry in log if "prop" in entry], ["tpose_fbx", "output_fbx"])

    def test_preferences_show_the_credit(self):
        log = self.draw(addon.GC_AIO_Preferences)
        self.assertEqual(log[0]["props"], {"url": "https://tiho.studio/"})

    def test_results_and_advanced_panels_draw(self):
        configure([fix("clips/Idle.fbx"), fix("bad/NoAnim.fbx")], self.output)
        self.assertIn({"label": "Nothing has been run yet."}, self.draw(addon.GC_AIO_PT_results))
        succeeded, _report = merge()
        self.assertTrue(succeeded)
        log = self.draw(addon.GC_AIO_PT_results)
        labels = [entry["label"] for entry in log if "label" in entry]
        self.assertIn("Exported 1 take(s), skipped 1.", labels)
        self.assertTrue(labels[2].startswith("SKIPPED NoAnim.fbx"), labels)
        self.assertIn("gcaio.copy_report", [entry.get("operator") for entry in log])
        advanced = [entry["prop"] for entry in self.draw(addon.GC_AIO_PT_advanced) if "prop" in entry]
        self.assertEqual(advanced, ["strict_rig_check", "fps_policy", "key_all_bones", "add_leaf_bones",
                                    "keep_result_scene", "nla_gap_frames"])

    def test_nothing_opens_a_browser_or_the_network(self):
        with open(os.path.join(ROOT, "addon", "__init__.py"), encoding="utf-8") as handle:
            source = handle.read()
        for forbidden in ("import webbrowser", "urllib", "import socket", "import requests", "http.client"):
            self.assertNotIn(forbidden, source)
        self.assertEqual(source.count('"wm.url_open"'), 1)
        configure([fix("clips/Idle.fbx")], self.output)
        merge()
        self.assertEqual(BROWSER_CALLS, [])

    def test_register_unregister_roundtrip(self):
        addon.unregister()
        self.assertFalse(hasattr(bpy.types.Scene, "gcaio_settings"))
        self.assertFalse(hasattr(bpy.types, "GC_AIO_PT_main_panel"))
        addon.register()
        self.assertTrue(hasattr(bpy.types.Scene, "gcaio_settings"))
        with self.assertRaises(RuntimeError):
            addon.register()  # a second copy must refuse to load
        self.assertTrue(hasattr(bpy.types, "GC_AIO_PT_main_panel"))


def main():
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    loader = unittest.TestLoader()
    if arguments:
        loader.testNamePatterns = [f"*{pattern}*" for pattern in arguments]
    suite = loader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
    print(f"\nBLENDER {bpy.app.version_string} | tests run: {result.testsRun} | "
          f"failures: {len(result.failures)} | errors: {len(result.errors)} | "
          f"skipped: {len(result.skipped)}")
    sys.stdout.flush()
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()

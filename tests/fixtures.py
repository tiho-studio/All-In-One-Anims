# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the synthetic FBX fixtures used by the integration tests.

Everything is built from scratch in Blender: a small box character with eight
bones, and a set of animation-only FBX files with distinct, known motion. No
third-party or private assets are involved.

Run directly:

    blender -b --factory-startup --python tests/fixtures.py -- <output folder>

or call ``ensure_fixtures(folder)`` from another script running in Blender.
`truth.json` stores the armature-space pose of every bone at every frame of
every clip, so tests can compare exported takes against their source motion.
"""

import json
import math
import os
import sys

import bpy

FIXTURE_VERSION = 6
TEXTURE_NAME = "Skin_Tex"

BONES = (
    # name, head, tail, parent
    ("Root", (0.0, 0.0, 0.0), (0.0, 0.25, 0.0), None),
    ("Hips", (0.0, 0.0, 1.0), (0.0, 0.0, 1.2), "Root"),
    ("Spine", (0.0, 0.0, 1.2), (0.0, 0.0, 1.6), "Hips"),
    ("Head", (0.0, 0.0, 1.6), (0.0, 0.0, 1.9), "Spine"),
    ("Arm_L", (0.2, 0.0, 1.5), (0.8, 0.0, 1.5), "Spine"),
    ("Arm_R", (-0.2, 0.0, 1.5), (-0.8, 0.0, 1.5), "Spine"),
    ("Leg_L", (0.15, 0.0, 1.0), (0.15, 0.0, 0.05), "Hips"),
    ("Leg_R", (-0.15, 0.0, 1.0), (-0.15, 0.0, 0.05), "Hips"),
)
BONE_NAMES = tuple(bone[0] for bone in BONES)

# Clip definitions: channels are (bone, property, axis index, amplitude, cycles, shape)
# shape "sin" oscillates, "ramp" travels from 0 to amplitude (used for root motion),
# "cos" starts away from the rest pose, "hold" never moves.
CLIPS = {
    "clips/Idle.fbx": dict(frames=40, fps=30, channels=[
        ("Spine", "rotation_euler", 0, 0.10, 1, "sin"), ("Head", "rotation_euler", 2, 0.25, 2, "sin")]),
    "clips/Walk_RootMotion.fbx": dict(frames=30, fps=30, channels=[
        ("Root", "location", 1, 1.5, 1, "ramp"),
        ("Leg_L", "rotation_euler", 0, 0.6, 1, "sin"), ("Leg_R", "rotation_euler", 0, -0.6, 1, "sin")]),
    "clips/Run_InPlace.fbx": dict(frames=20, fps=30, channels=[
        ("Leg_L", "rotation_euler", 0, 1.0, 1, "sin"), ("Leg_R", "rotation_euler", 0, -1.0, 1, "sin"),
        ("Arm_L", "rotation_euler", 2, 0.7, 1, "sin"), ("Arm_R", "rotation_euler", 2, 0.7, 1, "sin")]),
    "clips/Jump.fbx": dict(frames=24, fps=30, channels=[
        ("Hips", "location", 1, 0.5, 0.5, "sin"), ("Arm_L", "rotation_euler", 0, 0.9, 0.5, "sin")]),
    "dupA/Idle.fbx": dict(frames=16, fps=30, channels=[
        ("Arm_R", "rotation_euler", 0, 1.2, 1, "sin")]),
    "special/Wave Ünïcode 走.fbx": dict(frames=18, fps=30, channels=[
        ("Arm_R", "rotation_euler", 2, 1.1, 2, "sin")]),
    "special/SHOUT.FBX": dict(frames=12, fps=30, channels=[
        ("Head", "rotation_euler", 0, 0.5, 1, "sin")]),
    "special/HeldPose.fbx": dict(frames=10, fps=30, channels=[
        ("Arm_L", "rotation_euler", 0, 0.8, 0, "hold")]),
    # Hips held lower than in the T-pose for the whole clip, as in a sitting idle.
    "special/Sitting.fbx": dict(frames=20, fps=30, channels=[
        ("Hips", "location", 1, -0.3, 0, "hold"), ("Head", "rotation_euler", 2, 0.4, 1, "sin")]),
    # These two start in a pose that is not the T-pose. An animation-only FBX has no bind
    # pose, so Blender imports them with that first pose as their rest pose.
    "special/StartsPosed.fbx": dict(frames=30, fps=30, channels=[
        ("Arm_L", "rotation_euler", 0, 1.0, 1, "cos"), ("Arm_R", "rotation_euler", 2, 0.8, 1, "cos"),
        ("Spine", "rotation_euler", 0, 0.4, 1, "cos"), ("Leg_L", "rotation_euler", 0, 0.7, 1, "cos"),
        ("Hips", "location", 2, 0.2, 1, "cos"), ("Root", "location", 1, 1.0, 1, "ramp")]),
    "fps/Posed_60fps.fbx": dict(frames=60, fps=60, channels=[
        ("Arm_L", "rotation_euler", 2, 0.9, 1, "cos"), ("Head", "rotation_euler", 0, 0.5, 2, "cos"),
        ("Root", "location", 1, 1.2, 1, "ramp")]),
    "fps/Fast_60fps.fbx": dict(frames=60, fps=60, channels=[
        ("Spine", "rotation_euler", 2, 0.8, 1, "sin"), ("Root", "location", 1, 2.0, 1, "ramp")]),
    "fps/Film_24fps.fbx": dict(frames=24, fps=24, channels=[
        ("Head", "rotation_euler", 2, 0.9, 1, "sin")]),
}
for _index in range(1, 13):
    _bone = BONE_NAMES[1 + (_index % 7)]
    CLIPS[f"many/Clip_{_index:02d}.fbx"] = dict(frames=10 + 3 * _index, fps=30, channels=[
        (_bone, "rotation_euler", _index % 3, 0.2 + 0.07 * _index, 1, "sin"),
        ("Hips", "location", 2, 0.02 * _index, 1, "sin")])

# Clips whose skeleton deliberately does not match the character.
BAD_RIGS = {
    "bad/BadNames.fbx": "names",
    "bad/BadHierarchy.fbx": "hierarchy",
    "bad/BadRest.fbx": "rest",
    "bad/BadScale.fbx": "scale",
    "bad/BadProportions.fbx": "proportions",
}
BAD_CLIP = dict(frames=12, fps=30, channels=[
    ("Arm_R", "rotation_euler", 0, 0.9, 1, "sin"), ("Head", "rotation_euler", 2, 0.4, 1, "sin")])


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_rig(variant=None, with_mesh=False):
    """Create the armature (and optionally the skinned box mesh). Returns the armature."""
    scene = bpy.context.scene
    armature_data = bpy.data.armatures.new("Armature")
    armature = bpy.data.objects.new("Armature", armature_data)
    scene.collection.objects.link(armature)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode='EDIT')
    for name, head, tail, parent in BONES:
        bone = armature_data.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if variant == "rest" and name == "Arm_R":
            bone.tail = (-0.6, 0.0, 1.9)  # points up instead of sideways
        if variant == "proportions" and name in ("Leg_L", "Leg_R"):  # wider hips
            side = 0.35 if name == "Leg_L" else -0.35
            bone.head, bone.tail = (side, 0.0, 1.0), (side, 0.0, 0.05)
        if parent:
            bone.parent = armature_data.edit_bones[parent]
    if variant == "hierarchy":
        armature_data.edit_bones["Head"].parent = armature_data.edit_bones["Hips"]
    if variant == "names":
        armature_data.edit_bones["Arm_R"].name = "RightArm"
    bpy.ops.object.mode_set(mode='OBJECT')
    if variant == "scale":
        armature.scale = (2.0, 2.0, 2.0)
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = 'XYZ'

    if with_mesh:
        vertices, faces, groups = [], [], {}
        half = 0.06
        for name, head, tail, _parent in BONES:
            low = [min(head[i], tail[i]) - half for i in range(3)]
            high = [max(head[i], tail[i]) + half for i in range(3)]
            start = len(vertices)
            vertices += [(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1])
                         for z in (low[2], high[2])]
            for quad in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
                faces.append(tuple(start + index for index in quad))
            groups[name] = list(range(start, start + 8))
        mesh = bpy.data.meshes.new("Body")
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        material = bpy.data.materials.new("Skin_Mat")
        material.diffuse_color = (0.8, 0.45, 0.2, 1.0)
        if with_mesh:
            # A texture stored inside the FBX, the way Mixamo and other tools ship
            # characters, so the tests can check that it reaches the merged file.
            texture = bpy.data.images.new(TEXTURE_NAME, 4, 4)
            texture.pixels.foreach_set([0.8, 0.45, 0.2, 1.0] * 16)
            texture.file_format = 'PNG'
            texture.pack()
            material.use_nodes = True
            nodes = material.node_tree.nodes
            shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
            image_node = nodes.new("ShaderNodeTexImage")
            image_node.image = texture
            material.node_tree.links.new(image_node.outputs["Color"], shader.inputs["Base Color"])
        mesh.materials.append(material)
        body = bpy.data.objects.new("Body", mesh)
        scene.collection.objects.link(body)
        for name, indices in groups.items():
            body.vertex_groups.new(name=name).add(indices, 1.0, 'REPLACE')
        body.parent = armature
        modifier = body.modifiers.new("Armature", 'ARMATURE')
        modifier.object = armature
    return armature


def channel_value(amplitude, cycles, shape, step, frames):
    progress = step / frames
    if shape == "ramp":
        return amplitude * progress
    if shape == "hold":
        return amplitude
    if shape == "cos":
        return amplitude * math.cos(2.0 * math.pi * cycles * progress)
    return amplitude * math.sin(2.0 * math.pi * cycles * progress)


def animate(armature, clip, rename=None):
    """Key the clip on the armature, starting at frame 1."""
    rename = rename or {}
    scene = bpy.context.scene
    scene.render.fps = clip["fps"]
    scene.render.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = 1 + clip["frames"]
    for step in range(clip["frames"] + 1):
        for bone, prop, axis, amplitude, cycles, shape in clip["channels"]:
            pose_bone = armature.pose.bones[rename.get(bone, bone)]
            vector = getattr(pose_bone, prop)
            vector[axis] = channel_value(amplitude, cycles, shape, step, clip["frames"])
            pose_bone.keyframe_insert(prop, index=axis, frame=1 + step)


def sample_truth(armature, clip):
    scene = bpy.context.scene
    samples = {name: [] for name in BONE_NAMES}
    for step in range(clip["frames"] + 1):
        scene.frame_set(1 + step)
        for name in BONE_NAMES:
            matrix = armature.pose.bones[name].matrix
            samples[name].append([round(value, 6) for row in matrix for value in row])
    scene.frame_set(1)
    return samples


def export_animation(filepath, nla=False):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=filepath, check_existing=False, object_types={'ARMATURE'},
        add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=nla, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)


def generate(folder):
    truth = {}

    # The skinned T-pose character (no animation).
    reset()
    build_rig(with_mesh=True)
    os.makedirs(folder, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(folder, "Character_Tpose.fbx"), check_existing=False,
        object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False, bake_anim=False,
        path_mode='COPY', embed_textures=True)

    # Compatible animation-only clips.
    for relative, clip in CLIPS.items():
        reset()
        armature = build_rig()
        animate(armature, clip)
        truth[relative] = {"fps": clip["fps"], "frames": clip["frames"],
                           "bones": sample_truth(armature, clip)}
        export_animation(os.path.join(folder, relative))

    # A compatible clip that also carries the mesh.
    reset()
    armature = build_rig(with_mesh=True)
    animate(armature, CLIPS["clips/Jump.fbx"])
    truth["special/WithMesh.fbx"] = dict(truth["clips/Jump.fbx"])
    os.makedirs(os.path.join(folder, "special"), exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(folder, "special", "WithMesh.fbx"), check_existing=False,
        object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False, bake_anim=True,
        bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False)

    # Incompatible skeletons.
    for relative, variant in BAD_RIGS.items():
        reset()
        armature = build_rig(variant=variant)
        animate(armature, BAD_CLIP, rename={"Arm_R": "RightArm"} if variant == "names" else None)
        if variant == "rest":
            truth[relative] = {"fps": BAD_CLIP["fps"], "frames": BAD_CLIP["frames"],
                               "bones": sample_truth(armature, BAD_CLIP)}
        export_animation(os.path.join(folder, relative))

    # Skeleton only, no animation at all.
    reset()
    build_rig()
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(folder, "bad", "NoAnim.fbx"), check_existing=False,
        object_types={'ARMATURE'}, add_leaf_bones=False, bake_anim=False)

    # Two takes in one file.
    reset()
    armature = build_rig()
    track = armature.animation_data_create().nla_tracks.new()
    start = 1
    for take_name, clip_key in (("First", "clips/Idle.fbx"), ("Second", "clips/Jump.fbx")):
        armature.animation_data.action = None
        for pose_bone in armature.pose.bones:
            pose_bone.location = (0, 0, 0)
            pose_bone.rotation_euler = (0, 0, 0)
        animate(armature, CLIPS[clip_key])
        action = armature.animation_data.action
        action.name = take_name
        armature.animation_data.action = None
        strip = track.strips.new(take_name, start, action)
        strip.name = take_name
        start = int(strip.frame_end) + 5
    export_animation(os.path.join(folder, "bad", "TwoTakes.fbx"), nla=True)

    # Files that are not usable binary FBX.
    with open(os.path.join(folder, "bad", "Ascii.fbx"), "w", encoding="utf-8") as handle:
        handle.write("; FBX 7.4.0 project file\nFBXHeaderExtension:  {\n\tFBXVersion: 7400\n}\n")
    with open(os.path.join(folder, "clips", "Idle.fbx"), "rb") as handle:
        head = handle.read(700)
    with open(os.path.join(folder, "bad", "Truncated.fbx"), "wb") as handle:
        handle.write(head)
    open(os.path.join(folder, "bad", "Empty.fbx"), "wb").close()
    with open(os.path.join(folder, "bad", "NotFbx.fbx"), "w", encoding="utf-8") as handle:
        handle.write("This is a text file with an .fbx extension.\n")

    with open(os.path.join(folder, "truth.json"), "w", encoding="utf-8") as handle:
        json.dump({"version": FIXTURE_VERSION, "clips": truth}, handle)
    reset()


def ensure_fixtures(folder):
    """Generate the fixtures unless an up-to-date set is already there."""
    marker = os.path.join(folder, "truth.json")
    if os.path.isfile(marker):
        try:
            with open(marker, encoding="utf-8") as handle:
                if json.load(handle).get("version") == FIXTURE_VERSION:
                    return folder
        except (OSError, ValueError):
            pass
    generate(folder)
    return folder


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    target = arguments[0] if arguments else os.path.join(os.path.dirname(os.path.abspath(__file__)), "_fixtures")
    generate(target)
    print(f"Fixtures written to {target}")

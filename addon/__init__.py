bl_info = {
    "name": "Game Character All in One",
    "author": "tiho.studio",
    "doc_url": "https://tiho.studio/",
    "version": (2, 0, 1),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > All in One FBX Character",
    "description": "Free FBX animation merger by tiho.studio. Combine one skinned character with multiple named animation takes.",
    "category": "Import-Export",
}

"""Game Character All in One — by tiho.studio

Website: https://tiho.studio/

Blender add-on for combining a skinned character FBX with multiple
animation-only FBX files that use the same skeleton.

Important implementation notes:
- The FBX importer is used with animation disabled for the base character.
- Each animation FBX is imported separately, and its active armature Action
  is copied to the base armature.
- Blender 4.4+ Action Slots are explicitly assigned on the destination object
  and the created NLA strip.
- A single sequential NLA track is created. Each strip is named from the
  source FBX filename (without extension).
- FBX export uses NLA Strips only. All Actions export is deliberately not
  enabled, preventing duplicate AnimStacks.
- Source actions created during each temporary import are removed; pre-existing
  user actions in the scene are never globally deleted.

This tool is not a retargeter. Source and destination skeletons must have
compatible bone names, hierarchy, and rest-pose orientation.
"""

import bpy
import os
import traceback
from bpy.props import (
    StringProperty,
    BoolProperty,
    CollectionProperty,
    IntProperty,
    FloatProperty,
)
from bpy.types import (
    Operator,
    Panel,
    PropertyGroup,
    UIList,
    OperatorFileListElement,
)


# -----------------------------------------------------------------------------
# Add-on identity / logging
# -----------------------------------------------------------------------------

ADDON_LABEL = "Game Character All in One"
SIDEBAR_TAB = "All in One FBX Character"
STUDIO_NAME = "tiho.studio"
STUDIO_URL = "https://tiho.studio/"
NLA_TRACK_NAME = "All Imported Animations"
MERGER_LOG = []


def log(message):
    message = str(message)
    MERGER_LOG.append(message)
    print(f"[{ADDON_LABEL} | {STUDIO_NAME}] {message}")


# -----------------------------------------------------------------------------
# Properties
# -----------------------------------------------------------------------------

class GC_AIO_AnimationItem(PropertyGroup):
    filepath: StringProperty(
        name="Animation FBX",
        description="Animation-only FBX file exported from the same skeleton",
        subtype='FILE_PATH',
        default="",
    )


class GC_AIO_Settings(PropertyGroup):
    tpose_fbx: StringProperty(
        name="T-pose Skinned FBX",
        description="Base character FBX containing the mesh, skin weights, and skeleton",
        subtype='FILE_PATH',
        default="",
    )

    output_fbx: StringProperty(
        name="Output FBX",
        description="Destination FBX containing the character and all animation takes",
        subtype='FILE_PATH',
        default="//Character_With_All_Animations.fbx",
    )

    animations: CollectionProperty(type=GC_AIO_AnimationItem)
    active_animation_index: IntProperty(default=0)

    clear_scene_first: BoolProperty(
        name="Clear Scene Before Import",
        description="Delete scene objects before importing the base character. Existing datablocks/actions are not globally purged.",
        default=True,
    )

    delete_temp_rigs: BoolProperty(
        name="Delete Imported Animation Rigs",
        description="Delete temporary skeletons after their animation has been copied",
        default=True,
    )

    export_selected_only: BoolProperty(
        name="Export Character Objects Only",
        description="Export only the base character's mesh, armature, and related empties",
        default=True,
    )

    add_leaf_bones: BoolProperty(
        name="Add Leaf Bones",
        description="Usually keep OFF for game-engine character rigs",
        default=False,
    )

    skip_missing_bones: BoolProperty(
        name="Skip Animations with Unmatched Bones",
        description="Skip a source animation if it contains bones that do not exist on the base character",
        default=True,
    )

    key_all_bones: BoolProperty(
        name="Key All Bones",
        description="Force a baked key on every bone for target-application compatibility",
        default=True,
    )

    force_start_end_keying: BoolProperty(
        name="Force Start/End Keying",
        description="Add keys at the start and end of each exported animation take",
        default=True,
    )

    keep_actions_saved: BoolProperty(
        name="Keep Actions Saved",
        description="Keep the transferred Actions in the Blender file with fake users",
        default=True,
    )

    nla_gap_frames: IntProperty(
        name="Gap Between Preview Clips",
        description="Empty frames between clips on the sequential NLA preview track. This does not loop or repeat clips.",
        default=8,
        min=0,
        max=250,
    )

    bake_step: FloatProperty(
        name="Bake Sampling Step",
        description="Bake one sample every this many frames. Use 1.0 for frame-by-frame sampling.",
        default=1.0,
        min=0.01,
        max=100.0,
        precision=2,
    )


# -----------------------------------------------------------------------------
# Paths and file list
# -----------------------------------------------------------------------------

def clean_path(path):
    """Resolve Blender-relative paths and normalize the result."""
    if not path:
        return ""
    value = str(path).strip().strip('"').strip("'")
    return os.path.normpath(bpy.path.abspath(value))


def path_key(path):
    value = clean_path(path)
    return os.path.normcase(os.path.abspath(value)) if value else ""


def is_fbx_file(path):
    return bool(path) and path.lower().endswith(".fbx") and os.path.isfile(clean_path(path))


def unique_add_animation(settings, filepath):
    full = clean_path(filepath)
    if not full or not full.lower().endswith(".fbx"):
        return False
    key = path_key(full)
    existing = {path_key(item.filepath) for item in settings.animations if item.filepath}
    if key in existing:
        return False
    item = settings.animations.add()
    item.filepath = full
    settings.active_animation_index = len(settings.animations) - 1
    return True


def clip_name_from_path(filepath):
    """Use the source filename stem as the animation take name."""
    name = os.path.splitext(os.path.basename(clean_path(filepath)))[0].strip()
    return name or "Animation"


def make_unique_name(name, used_names):
    """Preserve the filename unless another input has the same basename."""
    if name not in used_names:
        used_names.add(name)
        return name
    index = 2
    while f"{name}_{index:02d}" in used_names:
        index += 1
    unique = f"{name}_{index:02d}"
    used_names.add(unique)
    return unique


# -----------------------------------------------------------------------------
# Scene and FBX import helpers
# -----------------------------------------------------------------------------

def clear_scene_objects():
    """Delete scene objects without globally purging user datablocks."""
    active = bpy.context.object
    if active and active.mode != 'OBJECT':
        try:
            bpy.ops.object.mode_set(mode='OBJECT')
        except Exception:
            pass
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)


def import_fbx(filepath, import_animation):
    filepath = clean_path(filepath)
    if not hasattr(bpy.ops, "import_scene") or not hasattr(bpy.ops.import_scene, "fbx"):
        raise RuntimeError(
            "Blender's FBX importer is not available. Enable/install the FBX import/export extension, then try again."
        )

    before_objects = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)

    result = bpy.ops.import_scene.fbx(
        filepath=filepath,
        use_anim=bool(import_animation),
    )
    if 'CANCELLED' in result:
        raise RuntimeError(f"Blender could not import FBX: {filepath}")

    bpy.context.view_layer.update()
    imported_objects = [obj for obj in bpy.data.objects if obj not in before_objects]
    imported_actions = [action for action in bpy.data.actions if action not in before_actions]
    return imported_objects, imported_actions


def find_armatures(objects):
    return [obj for obj in objects if obj.type == 'ARMATURE']


def find_meshes(objects):
    return [obj for obj in objects if obj.type == 'MESH']


def choose_main_armature(imported_objects):
    """Prefer an armature that actually drives one or more imported meshes."""
    armatures = find_armatures(imported_objects)
    if not armatures:
        return None

    meshes = find_meshes(imported_objects)
    scored = []
    for armature in armatures:
        score = 0
        for mesh in meshes:
            if mesh.parent == armature:
                score += 2
            for modifier in mesh.modifiers:
                if modifier.type == 'ARMATURE' and modifier.object == armature:
                    score += 5
        score += len(armature.data.bones) / 10000.0
        scored.append((score, armature))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[0][1]


def choose_animation_armature(imported_objects, main_armature):
    """Choose the imported armature with the best bone-name overlap."""
    armatures = find_armatures(imported_objects)
    if not armatures:
        return None

    main_names = {bone.name for bone in main_armature.data.bones}
    scored = []
    for armature in armatures:
        names = {bone.name for bone in armature.data.bones}
        missing = len(names - main_names)
        common = len(names & main_names)
        has_action = bool(armature.animation_data and armature.animation_data.action)
        exact_subset = missing == 0
        score = (int(exact_subset), common, int(has_action), -missing, len(names))
        scored.append((score, armature))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[0][1]


def clear_armature_animation(armature):
    if not armature or not armature.animation_data:
        return
    anim_data = armature.animation_data
    anim_data.action = None
    for track in list(anim_data.nla_tracks):
        anim_data.nla_tracks.remove(track)


def action_from_armature(armature):
    if armature and armature.animation_data:
        return armature.animation_data.action
    return None


def action_slot_for_id(action, id_data, preferred_slot=None):
    """Find an Action Slot compatible with the destination ID (Blender 4.4+)."""
    slots = getattr(action, "slots", None)
    if slots is None:
        return None  # Legacy Action API (Blender <= 4.3).
    if len(slots) == 0:
        return None

    id_type = getattr(id_data, "id_type", "OBJECT")
    preferred_name = getattr(preferred_slot, "name", None)

    if preferred_name:
        for slot in slots:
            if getattr(slot, "name", None) == preferred_name:
                target_type = getattr(slot, "target_id_type", id_type)
                if target_type in {id_type, 'UNSPECIFIED'}:
                    return slot

    for slot in slots:
        target_type = getattr(slot, "target_id_type", id_type)
        if target_type in {id_type, 'UNSPECIFIED'}:
            return slot
    return None


def bone_compatibility_report(main_armature, source_armature):
    main_bones = {bone.name: bone for bone in main_armature.data.bones}
    source_bones = {bone.name: bone for bone in source_armature.data.bones}
    missing = sorted(set(source_bones) - set(main_bones))
    common = set(source_bones) & set(main_bones)

    hierarchy_mismatches = []
    rest_pose_mismatches = []
    for name in sorted(common):
        src_bone = source_bones[name]
        dst_bone = main_bones[name]
        src_parent = src_bone.parent.name if src_bone.parent else None
        dst_parent = dst_bone.parent.name if dst_bone.parent else None
        if src_parent != dst_parent:
            hierarchy_mismatches.append((name, src_parent, dst_parent))

        try:
            max_delta = max(
                abs(src_bone.matrix_local[row][col] - dst_bone.matrix_local[row][col])
                for row in range(4)
                for col in range(4)
            )
            if max_delta > 0.05:
                rest_pose_mismatches.append((name, max_delta))
        except Exception:
            pass

    return {
        "main_count": len(main_bones),
        "source_count": len(source_bones),
        "common_count": len(common),
        "missing": missing,
        "hierarchy_mismatches": hierarchy_mismatches,
        "rest_pose_mismatches": rest_pose_mismatches,
    }


def remove_action_safely(action):
    if not action:
        return
    try:
        action.use_fake_user = False
        bpy.data.actions.remove(action, do_unlink=True)
    except Exception as exc:
        log(f"Could not remove temporary Action '{getattr(action, 'name', '<unknown>')}': {exc}")


def remove_imported_actions(imported_actions, keep_action=None):
    """Remove only actions created by this one temporary FBX import."""
    for action in list(imported_actions or []):
        if action == keep_action:
            continue
        if action.name in bpy.data.actions:
            remove_action_safely(action)


def delete_objects(objects):
    objects = [obj for obj in (objects or []) if obj and obj.name in bpy.data.objects]
    if not objects:
        return
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.ops.object.delete(use_global=False)


def assign_action_slot(anim_data, action, id_data, preferred_slot=None):
    """Assign Action and explicitly bind its slot where the API supports slots."""
    anim_data.action = action
    if hasattr(anim_data, "action_slot"):
        slot = action_slot_for_id(action, id_data, preferred_slot)
        if slot is None:
            raise RuntimeError(
                f"Action '{action.name}' has no slot compatible with the destination armature object."
            )
        anim_data.action_slot = slot
        return slot
    return None


def copy_action_for_main_rig(source_action, source_armature, main_armature, clip_name, keep_saved):
    if not main_armature.animation_data:
        main_armature.animation_data_create()

    source_slot = None
    if source_armature.animation_data:
        source_slot = getattr(source_armature.animation_data, "action_slot", None)

    new_action = source_action.copy()
    new_action.name = clip_name
    new_action["gcaio_take_name"] = clip_name

    # Blender 4.4+ needs a suitable Action Slot assigned explicitly in cases
    # where automatic slot selection cannot determine the intended destination.
    assign_action_slot(
        main_armature.animation_data,
        new_action,
        main_armature,
        preferred_slot=source_slot,
    )

    if keep_saved:
        new_action.use_fake_user = True
    return new_action


def create_sequential_nla_strip(main_armature, action, clip_name, start_frame):
    """Create one non-repeating NLA strip and preserve its source clip range."""
    anim_data = main_armature.animation_data_create()

    if not anim_data.nla_tracks:
        track = anim_data.nla_tracks.new()
        track.name = NLA_TRACK_NAME
    else:
        track = anim_data.nla_tracks[0]
        track.name = NLA_TRACK_NAME

    # A single sequential track makes previewing the merged clips easier.
    # The FBX exporter still writes each non-muted strip as its own AnimStack.
    frame_start_action, frame_end_action = action.frame_range
    frame_start_action = float(frame_start_action)
    frame_end_action = float(frame_end_action)
    duration = max(1.0, frame_end_action - frame_start_action)

    strip = track.strips.new(clip_name, int(round(start_frame)), action)
    strip.name = clip_name
    strip.action_frame_start = frame_start_action
    strip.action_frame_end = frame_end_action
    strip.frame_start = float(start_frame)
    try:
        strip.frame_end = float(start_frame) + duration
    except Exception:
        # frame_end_ui is available in current Blender releases and is a
        # suitable fallback if the raw frame_end setter is restricted.
        if hasattr(strip, "frame_end_ui"):
            strip.frame_end_ui = float(start_frame) + duration

    strip.repeat = 1.0
    strip.scale = 1.0
    strip.blend_type = 'REPLACE'
    strip.extrapolation = 'NOTHING'
    strip.influence = 1.0
    strip.blend_in = 0.0
    strip.blend_out = 0.0
    strip.mute = False
    if hasattr(strip, "use_animated_time"):
        strip.use_animated_time = False
    if hasattr(strip, "use_animated_time_cyclic"):
        strip.use_animated_time_cyclic = False

    # Explicitly bind the strip to the compatible slot (Blender 4.4+).
    if hasattr(strip, "action_slot"):
        slot = action_slot_for_id(action, main_armature)
        if slot is None:
            raise RuntimeError(f"Could not find an Action Slot for NLA strip '{clip_name}'.")
        strip.action_slot = slot

    track.mute = False
    track.is_solo = False

    # The active Action must be empty; FBX export will use the NLA strips only.
    anim_data.action = None
    return strip


def select_objects(objects):
    bpy.ops.object.select_all(action='DESELECT')
    valid = [obj for obj in (objects or []) if obj and obj.name in bpy.data.objects]
    for obj in valid:
        obj.select_set(True)
    return valid


# -----------------------------------------------------------------------------
# Operators: add / remove source files
# -----------------------------------------------------------------------------

class GC_AIO_OT_add_animation(Operator):
    bl_idname = "gcaio.add_animation"
    bl_label = "Add Animation FBX(s)"
    bl_description = "Open a file browser and add one or more animation FBX files"

    filepath: StringProperty(subtype='FILE_PATH')
    directory: StringProperty(subtype='DIR_PATH')
    files: CollectionProperty(type=OperatorFileListElement)
    filter_glob: StringProperty(default="*.fbx;*.FBX", options={'HIDDEN'})

    def execute(self, context):
        settings = context.scene.gcaio_settings
        added = 0
        if self.files:
            folder = clean_path(self.directory)
            for file_item in self.files:
                if file_item.name.lower().endswith(".fbx"):
                    if unique_add_animation(settings, os.path.join(folder, file_item.name)):
                        added += 1
        elif self.filepath and self.filepath.lower().endswith(".fbx"):
            if unique_add_animation(settings, self.filepath):
                added += 1

        if added:
            self.report({'INFO'}, f"Added {added} animation FBX file(s).")
        else:
            self.report({'WARNING'}, "No new FBX files were added.")
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


class GC_AIO_OT_add_empty_slot(Operator):
    bl_idname = "gcaio.add_empty_slot"
    bl_label = "Add Empty Slot"
    bl_description = "Add an empty animation slot that can be filled manually"

    def execute(self, context):
        settings = context.scene.gcaio_settings
        item = settings.animations.add()
        item.filepath = ""
        settings.active_animation_index = len(settings.animations) - 1
        return {'FINISHED'}


class GC_AIO_OT_remove_animation(Operator):
    bl_idname = "gcaio.remove_animation"
    bl_label = "Remove Selected Animation"
    bl_description = "Remove the selected animation FBX from the list"

    def execute(self, context):
        settings = context.scene.gcaio_settings
        index = settings.active_animation_index
        if 0 <= index < len(settings.animations):
            settings.animations.remove(index)
            settings.active_animation_index = min(index, len(settings.animations) - 1)
        return {'FINISHED'}


class GC_AIO_OT_clear_animations(Operator):
    bl_idname = "gcaio.clear_animations"
    bl_label = "Clear Animation List"
    bl_description = "Remove all animation FBX entries from the list"

    def execute(self, context):
        settings = context.scene.gcaio_settings
        settings.animations.clear()
        settings.active_animation_index = 0
        return {'FINISHED'}


class GC_AIO_OT_add_folder(Operator):
    bl_idname = "gcaio.add_folder"
    bl_label = "Add All FBX From Folder"
    bl_description = "Add every FBX file in a selected folder, excluding the selected T-pose FBX"

    directory: StringProperty(subtype='DIR_PATH')

    def execute(self, context):
        settings = context.scene.gcaio_settings
        folder = clean_path(self.directory)
        if not os.path.isdir(folder):
            self.report({'ERROR'}, "Please choose a valid folder.")
            return {'CANCELLED'}

        base_key = path_key(settings.tpose_fbx) if settings.tpose_fbx else ""
        added = 0
        for filename in sorted(os.listdir(folder), key=lambda value: value.casefold()):
            if not filename.lower().endswith(".fbx"):
                continue
            full_path = os.path.join(folder, filename)
            if base_key and path_key(full_path) == base_key:
                continue
            if unique_add_animation(settings, full_path):
                added += 1

        self.report({'INFO'}, f"Added {added} animation FBX file(s).")
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


# -----------------------------------------------------------------------------
# Main merge/export operator
# -----------------------------------------------------------------------------

class GC_AIO_OT_merge_export(Operator):
    bl_idname = "gcaio.merge_export"
    bl_label = "Merge and Export FBX"
    bl_description = "Combine the skinned character with the selected animation FBXs and export named animation takes"

    def execute(self, context):
        settings = context.scene.gcaio_settings
        MERGER_LOG.clear()

        try:
            tpose_path = clean_path(settings.tpose_fbx)
            output_path = clean_path(settings.output_fbx)
            anim_paths = [clean_path(item.filepath) for item in settings.animations if item.filepath.strip()]

            if not tpose_path or not os.path.isfile(tpose_path):
                self.report({'ERROR'}, "Choose a valid skinned T-pose FBX first.")
                return {'CANCELLED'}
            if not output_path or not output_path.lower().endswith(".fbx"):
                self.report({'ERROR'}, "Choose an output path ending in .fbx.")
                return {'CANCELLED'}
            if not anim_paths:
                self.report({'ERROR'}, "Add at least one animation-only FBX.")
                return {'CANCELLED'}

            # De-duplicate manually entered paths as well as UI-added paths.
            deduplicated = []
            seen_paths = set()
            for path in anim_paths:
                key = path_key(path)
                if key and key not in seen_paths:
                    seen_paths.add(key)
                    deduplicated.append(path)
            anim_paths = deduplicated

            if path_key(output_path) == path_key(tpose_path) or path_key(output_path) in seen_paths:
                self.report({'ERROR'}, "The output FBX must not overwrite the T-pose or an input animation FBX.")
                return {'CANCELLED'}

            missing_files = [path for path in anim_paths if not os.path.isfile(path)]
            if missing_files:
                self.report({'ERROR'}, f"Animation file does not exist: {missing_files[0]}")
                log(f"Missing animation file: {missing_files[0]}")
                return {'CANCELLED'}

            output_dir = os.path.dirname(output_path)
            if output_dir:
                os.makedirs(output_dir, exist_ok=True)

            if settings.clear_scene_first:
                log("Clearing scene objects before import.")
                clear_scene_objects()

            log(f"Importing base character (animation import disabled): {tpose_path}")
            main_objects, tpose_actions = import_fbx(tpose_path, import_animation=False)
            main_armature = choose_main_armature(main_objects)
            if not main_armature:
                remove_imported_actions(tpose_actions)
                self.report({'ERROR'}, "No armature was found in the T-pose FBX.")
                return {'CANCELLED'}

            main_armature.name = "GCAIO_Main_Armature"
            main_armature.data.name = "GCAIO_Main_Armature_Data"
            clear_armature_animation(main_armature)
            remove_imported_actions(tpose_actions)
            log(
                f"Base rig: {main_armature.name} with {len(main_armature.data.bones)} bones; "
                f"{len(find_meshes(main_objects))} mesh object(s) imported."
            )

            # One sequential NLA track: each strip is a separate FBX AnimStack.
            main_armature.animation_data_create()
            nla_track = main_armature.animation_data.nla_tracks.new()
            nla_track.name = NLA_TRACK_NAME

            used_clip_names = set()
            imported_count = 0
            skipped_count = 0
            cursor_frame = 1.0
            all_created_actions = []
            target_fps = None

            for animation_path in anim_paths:
                base_clip_name = clip_name_from_path(animation_path)
                clip_name = make_unique_name(base_clip_name, used_clip_names)
                log(f"Importing animation FBX: {os.path.basename(animation_path)}")

                imported_anim_objects = []
                imported_anim_actions = []
                source_armature = None
                source_action = None
                copied_action = None
                created_strip = None

                try:
                    imported_anim_objects, imported_anim_actions = import_fbx(
                        animation_path,
                        import_animation=True,
                    )

                    # Keep all clips on one scene frame rate. Blender's FBX importer
                    # may update the scene FPS from each source file; mixing rates
                    # without resampling would change playback speed.
                    imported_rate = context.scene.render.fps / context.scene.render.fps_base
                    if target_fps is None:
                        target_fps = (context.scene.render.fps, context.scene.render.fps_base, imported_rate)
                        log(f"Using {imported_rate:g} FPS from the first animation as the target rate.")
                    elif abs(imported_rate - target_fps[2]) > 0.05:
                        log(
                            f"SKIPPED '{clip_name}': source FPS {imported_rate:g} does not match "
                            f"the first animation ({target_fps[2]:g} FPS). Export all source clips at the same FPS."
                        )
                        skipped_count += 1
                        continue

                    source_armature = choose_animation_armature(imported_anim_objects, main_armature)
                    if not source_armature:
                        log(f"SKIPPED '{clip_name}': no armature found in the animation FBX.")
                        skipped_count += 1
                        continue

                    source_action = action_from_armature(source_armature)
                    if not source_action:
                        log(f"SKIPPED '{clip_name}': the imported armature has no active animation Action.")
                        skipped_count += 1
                        continue

                    compatibility = bone_compatibility_report(main_armature, source_armature)
                    log(
                        f"Bone check '{clip_name}': base={compatibility['main_count']}, "
                        f"source={compatibility['source_count']}, "
                        f"common={compatibility['common_count']}, "
                        f"source bones missing on base={len(compatibility['missing'])}."
                    )

                    if compatibility['missing']:
                        log(f"Missing source bone names: {compatibility['missing'][:20]}")
                        if settings.skip_missing_bones:
                            log(f"SKIPPED '{clip_name}' because source bone names do not exist on the base rig.")
                            skipped_count += 1
                            continue

                    if compatibility['hierarchy_mismatches']:
                        log(
                            f"WARNING '{clip_name}': {len(compatibility['hierarchy_mismatches'])} shared bone(s) "
                            "have different parent names. Results may be incorrect."
                        )
                    if compatibility['rest_pose_mismatches']:
                        log(
                            f"WARNING '{clip_name}': rest-pose matrices differ on "
                            f"{len(compatibility['rest_pose_mismatches'])} shared bone(s). Results may be incorrect."
                        )

                    source_slot = None
                    if source_armature.animation_data:
                        source_slot = getattr(source_armature.animation_data, "action_slot", None)

                    copied_action = source_action.copy()
                    copied_action.name = clip_name
                    copied_action["gcaio_take_name"] = clip_name
                    copied_action["gcaio_source_fbx"] = os.path.basename(animation_path)

                    # Explicit Action Slot transfer is essential for Blender 4.4+.
                    if hasattr(main_armature.animation_data, "action_slot"):
                        target_slot = action_slot_for_id(copied_action, main_armature, source_slot)
                        if target_slot is None:
                            raise RuntimeError(
                                f"The copied Action '{clip_name}' has no slot compatible with the base armature object."
                            )
                        main_armature.animation_data.action = copied_action
                        main_armature.animation_data.action_slot = target_slot
                    else:
                        main_armature.animation_data.action = copied_action

                    if settings.keep_actions_saved:
                        copied_action.use_fake_user = True
                    all_created_actions.append(copied_action)

                    # Place the action on the one sequential NLA track.
                    created_strip = nla_track.strips.new(clip_name, int(round(cursor_frame)), copied_action)
                    strip = created_strip
                    strip.name = clip_name
                    frame_start_action, frame_end_action = copied_action.frame_range
                    frame_start_action = float(frame_start_action)
                    frame_end_action = float(frame_end_action)
                    duration = max(1.0, frame_end_action - frame_start_action)
                    strip.action_frame_start = frame_start_action
                    strip.action_frame_end = frame_end_action
                    strip.frame_start = cursor_frame
                    try:
                        strip.frame_end = cursor_frame + duration
                    except Exception:
                        if hasattr(strip, "frame_end_ui"):
                            strip.frame_end_ui = cursor_frame + duration
                    strip.repeat = 1.0
                    strip.scale = 1.0
                    strip.blend_type = 'REPLACE'
                    strip.extrapolation = 'NOTHING'
                    strip.influence = 1.0
                    strip.blend_in = 0.0
                    strip.blend_out = 0.0
                    strip.mute = False
                    if hasattr(strip, "use_animated_time"):
                        strip.use_animated_time = False
                    if hasattr(strip, "use_animated_time_cyclic"):
                        strip.use_animated_time_cyclic = False

                    if hasattr(strip, "action_slot"):
                        target_slot = action_slot_for_id(copied_action, main_armature, source_slot)
                        if target_slot is None:
                            raise RuntimeError(f"Could not assign Action Slot to NLA strip '{clip_name}'.")
                        strip.action_slot = target_slot

                    cursor_frame = float(strip.frame_end) + float(settings.nla_gap_frames) + 1.0
                    imported_count += 1
                    log(
                        f"Added take '{clip_name}' from source '{os.path.basename(animation_path)}' "
                        f"(action frames {frame_start_action:g}-{frame_end_action:g})."
                    )

                except Exception as animation_exc:
                    skipped_count += 1
                    log(f"SKIPPED '{clip_name}' due to error: {animation_exc}")
                    if created_strip:
                        try:
                            nla_track.strips.remove(created_strip)
                        except Exception:
                            pass
                    if copied_action and copied_action in bpy.data.actions:
                        remove_action_safely(copied_action)
                        if copied_action in all_created_actions:
                            all_created_actions.remove(copied_action)

                finally:
                    # Clear the temporary armature's active action before removing
                    # imported Actions. Never delete unrelated actions from the scene.
                    if source_armature and source_armature.animation_data:
                        try:
                            source_armature.animation_data.action = None
                        except Exception:
                            pass
                    if settings.delete_temp_rigs:
                        delete_objects(imported_anim_objects)
                    remove_imported_actions(imported_anim_actions)
                    if target_fps is not None:
                        context.scene.render.fps = target_fps[0]
                        context.scene.render.fps_base = target_fps[1]

            # Restore the common source frame rate after the last FBX import.
            if target_fps is not None:
                context.scene.render.fps = target_fps[0]
                context.scene.render.fps_base = target_fps[1]
                log(f"Scene FPS restored to {target_fps[2]:g} for export.")

            # No active action: the NLA track is the single source of animation data.
            if main_armature.animation_data:
                main_armature.animation_data.action = None
                for track in main_armature.animation_data.nla_tracks:
                    track.mute = False
                    track.is_solo = False
                    for strip in track.strips:
                        strip.mute = False
                        strip.repeat = 1.0
                        strip.scale = 1.0
                        strip.blend_type = 'REPLACE'
                        strip.extrapolation = 'NOTHING'

            if imported_count == 0:
                self.report({'ERROR'}, "No compatible animation clips were imported. See the Blender console log.")
                log("No clips were created; export cancelled.")
                return {'CANCELLED'}

            # Set scene preview range to contain the sequential strips.
            context.scene.frame_start = 1
            context.scene.frame_end = max(2, int(round(cursor_frame)))
            context.scene.frame_set(1)

            # Select only the original base-character objects for export.
            objects_to_export = [obj for obj in main_objects if obj.name in bpy.data.objects]
            if main_armature not in objects_to_export:
                objects_to_export.append(main_armature)
            if settings.export_selected_only:
                valid_selection = select_objects(objects_to_export)
            else:
                bpy.ops.object.select_all(action='SELECT')
                valid_selection = list(context.scene.objects)
            if main_armature.name in bpy.context.view_layer.objects:
                bpy.context.view_layer.objects.active = main_armature

            if not hasattr(bpy.ops, "export_scene") or not hasattr(bpy.ops.export_scene, "fbx"):
                raise RuntimeError(
                    "Blender's FBX exporter is not available. Enable/install the FBX import/export extension, then try again."
                )

            log(f"Exporting {imported_count} named NLA strip(s) to: {output_path}")
            bpy.ops.export_scene.fbx(
                filepath=output_path,
                use_selection=bool(settings.export_selected_only),
                object_types={'ARMATURE', 'MESH', 'EMPTY'},
                add_leaf_bones=bool(settings.add_leaf_bones),
                bake_anim=True,
                bake_anim_use_all_bones=bool(settings.key_all_bones),
                bake_anim_use_nla_strips=True,
                bake_anim_use_all_actions=False,
                bake_anim_force_startend_keying=bool(settings.force_start_end_keying),
                bake_anim_step=float(settings.bake_step),
                bake_anim_simplify_factor=0.0,
                axis_forward='-Z',
                axis_up='Y',
                path_mode='AUTO',
            )

            log("Export complete. FBX exporter was configured for NLA Strips only (All Actions OFF).")
            log("Expected take names: " + ", ".join(strip.name for strip in nla_track.strips))
            self.report(
                {'INFO'},
                f"Exported {imported_count} animation(s); skipped {skipped_count}. Check the console for details.",
            )
            return {'FINISHED'}

        except Exception as exc:
            log(f"FATAL ERROR: {exc}")
            log(traceback.format_exc())
            self.report({'ERROR'}, f"Merge/export failed: {exc}. See the Blender console for details.")
            return {'CANCELLED'}


class GC_AIO_OT_print_log(Operator):
    bl_idname = "gcaio.print_log"
    bl_label = "Print Log to Console"
    bl_description = "Print the latest merge report to Blender's system console"

    def execute(self, context):
        print("\n" + "=" * 72)
        print(f"{ADDON_LABEL} - LAST RUN LOG")
        print("=" * 72)
        print("\n".join(MERGER_LOG) if MERGER_LOG else "No merge has been run yet.")
        print("=" * 72 + "\n")
        return {'FINISHED'}


# -----------------------------------------------------------------------------
# UI
# -----------------------------------------------------------------------------

class GC_AIO_UL_animation_list(UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            row = layout.row(align=True)
            if item.filepath:
                path = clean_path(item.filepath)
                name = os.path.basename(path)
                file_icon = 'ANIM_DATA' if os.path.isfile(path) else 'ERROR'
            else:
                name = "Empty animation slot"
                file_icon = 'DOT'
            row.label(text=name, icon=file_icon)
        elif self.layout_type == 'GRID':
            layout.alignment = 'CENTER'
            layout.label(text="", icon='ANIM_DATA')


class GC_AIO_PT_main_panel(Panel):
    bl_label = ADDON_LABEL
    bl_idname = "GC_AIO_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = SIDEBAR_TAB

    def draw(self, context):
        layout = self.layout
        settings = context.scene.gcaio_settings

        # Visible credit; opens the default browser only when clicked.
        credit = layout.row(align=True)
        credit.operator("wm.url_open", text=STUDIO_NAME, icon='URL').url = STUDIO_URL
        credit.label(text="Free add-on")

        box = layout.box()
        box.label(text="1. Main Character", icon='ARMATURE_DATA')
        box.prop(settings, "tpose_fbx", text="T-pose Skinned FBX")

        box = layout.box()
        box.label(text="2. Animation FBXs", icon='ACTION')
        row = box.row()
        row.template_list(
            "GC_AIO_UL_animation_list",
            "",
            settings,
            "animations",
            settings,
            "active_animation_index",
            rows=5,
        )
        buttons = row.column(align=True)
        buttons.operator("gcaio.add_animation", text="", icon='FILEBROWSER')
        buttons.operator("gcaio.add_empty_slot", text="", icon='ADD')
        buttons.operator("gcaio.remove_animation", text="", icon='REMOVE')
        buttons.operator("gcaio.clear_animations", text="", icon='TRASH')

        if 0 <= settings.active_animation_index < len(settings.animations):
            selected_item = settings.animations[settings.active_animation_index]
            box.prop(selected_item, "filepath", text="Selected")

        box.operator("gcaio.add_folder", text="Add All FBX From Folder", icon='FILE_FOLDER')
        box.label(text="Use one animation clip per FBX for the clearest results.", icon='INFO')

        box = layout.box()
        box.label(text="3. Output", icon='EXPORT')
        box.prop(settings, "output_fbx", text="Output FBX")

        box = layout.box()
        box.label(text="Options", icon='PREFERENCES')
        box.prop(settings, "clear_scene_first")
        box.prop(settings, "delete_temp_rigs")
        box.prop(settings, "export_selected_only")
        box.prop(settings, "add_leaf_bones")
        box.separator()
        box.label(text="Rig Validation", icon='BONE_DATA')
        box.prop(settings, "skip_missing_bones")
        box.separator()
        box.label(text="Animation Export", icon='ACTION')
        box.label(text="NLA Strips only; All Actions is disabled to prevent duplicate takes.", icon='CHECKMARK')
        box.prop(settings, "key_all_bones")
        box.prop(settings, "force_start_end_keying")
        box.prop(settings, "keep_actions_saved")
        box.prop(settings, "nla_gap_frames")
        box.prop(settings, "bake_step")

        layout.separator()
        layout.operator("gcaio.merge_export", icon='PLAY')
        layout.operator("gcaio.print_log", icon='CONSOLE')


# -----------------------------------------------------------------------------
# Registration
# -----------------------------------------------------------------------------

CLASSES = (
    GC_AIO_AnimationItem,
    GC_AIO_Settings,
    GC_AIO_OT_add_animation,
    GC_AIO_OT_add_empty_slot,
    GC_AIO_OT_remove_animation,
    GC_AIO_OT_clear_animations,
    GC_AIO_OT_add_folder,
    GC_AIO_OT_merge_export,
    GC_AIO_OT_print_log,
    GC_AIO_UL_animation_list,
    GC_AIO_PT_main_panel,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.gcaio_settings = bpy.props.PointerProperty(type=GC_AIO_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "gcaio_settings"):
        del bpy.types.Scene.gcaio_settings
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass


if __name__ == "__main__":
    register()

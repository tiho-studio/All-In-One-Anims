# SPDX-License-Identifier: GPL-3.0-or-later
# Game Character All in One - free Blender add-on by tiho.studio
# https://tiho.studio/

"""Game Character All in One - by tiho.studio (https://tiho.studio/).

Combines one skinned character FBX with any number of animation-only FBX files
that use the same skeleton, and writes a single FBX that holds the character
plus one named animation take per accepted source file.

How it works, in short:

* Every input is read by a small built-in binary FBX reader first, so problems
  (missing files, ASCII FBX, no animation, several takes, unknown bones) are
  reported before Blender imports anything.
* All work happens in a temporary scene. The scene you were working in, its
  objects and your Actions are never deleted or modified.
* Each accepted clip becomes exactly one NLA strip named after its source file.
  The FBX exporter runs in "NLA Strips" mode only, so there is one AnimStack per
  strip and no duplicate or scene-wide take.
* The written file is read back and checked (take names, count, animated
  curves, duration, skeleton and skin) before it replaces the output path.

This is not a retargeter: clips must share bone names, hierarchy, rest pose and
scale with the base character.
"""

bl_info = {
    "name": "Game Character All in One",
    "author": "tiho.studio",
    "version": (2, 1, 1),
    "blender": (5, 3, 0),
    "location": "View3D > Sidebar > All in One FBX Character",
    "description": "Free FBX animation merger by tiho.studio. Combine one skinned "
                   "character with any number of named animation takes.",
    "doc_url": "https://tiho.studio/",
    "tracker_url": "https://github.com/tiho-studio/All-In-One-Anims/issues",
    "category": "Import-Export",
}

import math
import mmap
import os
import re
import struct
import textwrap
import traceback
import zlib

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import (
    AddonPreferences,
    Menu,
    Operator,
    OperatorFileListElement,
    Panel,
    PropertyGroup,
    UIList,
)
from bpy_extras import anim_utils

# -----------------------------------------------------------------------------
# Identity
# -----------------------------------------------------------------------------

ADDON_LABEL = "Game Character All in One"
ADDON_VERSION = ".".join(str(part) for part in bl_info["version"])
SIDEBAR_TAB = "All in One FBX Character"
STUDIO_NAME = "tiho.studio"
STUDIO_URL = "https://tiho.studio/"

NLA_TRACK_NAME = "All Imported Animations"
WORK_SCENE_NAME = "All in One - Working"
RESULT_SCENE_NAME = "All in One Result"
OWNED_TAG = "gcaio_owned"
TEMP_SUFFIX = ".gcaio_tmp.fbx"

# NLA strip names are limited to 63 bytes of UTF-8 in Blender; the FBX exporter
# uses the strip name as the take (AnimStack) name.
MAX_TAKE_NAME_BYTES = 63

# Rig compatibility tolerances.
REST_ANGLE_TOLERANCE_DEG = 1.0
REST_OFFSET_TOLERANCE = 0.01  # fraction of the rig size
SCALE_TOLERANCE = 0.01
FPS_TOLERANCE = 0.01

LAST_RESULT = None


# -----------------------------------------------------------------------------
# Minimal binary FBX reader (no bpy)
# -----------------------------------------------------------------------------
# Only what the add-on needs: frame rate, animation takes and their curves,
# skeleton nodes, skin deformers. Mesh data is skipped without being read.

FBX_MAGIC = b"Kaydara FBX Binary  \x00"
FBX_KTIME_V7 = 46186158000
FBX_KTIME_V8 = 141120000
FBX_MIN_VERSION = 7100
FBX_NAME_SEPARATOR = b"\x00\x01"
# TimeMode enum -> frames per second (same table as Blender's FBX add-on).
FBX_TIME_MODES = {
    1: 120.0, 2: 100.0, 3: 60.0, 4: 50.0, 5: 48.0, 6: 30.0, 7: 30.0,
    8: 30.0 / 1.001, 9: 30.0 / 1.001, 10: 25.0, 11: 24.0, 13: 24.0 / 1.001,
    15: 96.0, 16: 72.0, 17: 60.0 / 1.001, 18: 120.0 / 1.001,
}
FBX_BONE_TYPES = {"LimbNode", "Root"}
_FBX_SCALARS = {
    b"Y": "<h", b"C": "<?", b"I": "<i", b"F": "<f", b"D": "<d", b"L": "<q",
}
_FBX_ARRAYS = {b"f": "f", b"d": "d", b"l": "q", b"i": "i", b"b": "b"}


class FbxReadError(Exception):
    """The file cannot be used as a binary FBX."""


class FbxTake:
    def __init__(self, name):
        self.name = name
        self.duration = 0.0      # seconds
        self.curve_count = 0     # curves that hold at least one key
        self.key_count = 0
        self.has_motion = False  # at least one curve changes value
        self.animated_nodes = set()


class FbxInfo:
    def __init__(self):
        self.version = 0
        self.fps = 0.0
        self.takes = []
        self.bones = {}          # bone name -> parent bone name or None
        self.skin_count = 0
        self.mesh_count = 0

    @property
    def keyed_takes(self):
        return [take for take in self.takes if take.curve_count > 0]


def _fbx_text(raw):
    return raw.split(FBX_NAME_SEPARATOR)[0].decode("utf-8", "replace")


class _FbxReader:
    def __init__(self, data):
        self.data = data
        self.size = len(data)
        if self.size < 27 or data[:21] != FBX_MAGIC:
            head = bytes(data[:4096])
            if b"FBXHeaderExtension" in head or head.lstrip().startswith(b";"):
                raise FbxReadError(
                    "this is an ASCII (text) FBX. Blender's FBX importer only reads binary FBX; "
                    "re-export it as binary")
            raise FbxReadError("this is not an FBX file")
        self.version = struct.unpack_from("<I", data, 23)[0]
        if self.version < FBX_MIN_VERSION:
            raise FbxReadError(
                f"FBX version {self.version} is too old for Blender's importer "
                f"(needs {FBX_MIN_VERSION} or newer)")
        self.wide = self.version >= 7500
        self.header = struct.Struct("<QQQ" if self.wide else "<III")

    def children(self, pos, end):
        """Yield (name, prop_count, props_pos, children_pos, node_end)."""
        header_size = self.header.size
        while pos + header_size + 1 <= end:
            node_end, prop_count, props_len = self.header.unpack_from(self.data, pos)
            if node_end == 0:
                return
            if node_end > self.size or node_end <= pos:
                raise FbxReadError("the file is truncated or corrupt")
            name_len = self.data[pos + header_size]
            name_pos = pos + header_size + 1
            name = bytes(self.data[name_pos:name_pos + name_len])
            props_pos = name_pos + name_len
            yield name, prop_count, props_pos, props_pos + props_len, node_end
            pos = node_end

    def props(self, pos, count, arrays=False):
        data = self.data
        values = []
        for _ in range(count):
            kind = bytes(data[pos:pos + 1])
            pos += 1
            if kind in _FBX_SCALARS:
                fmt = _FBX_SCALARS[kind]
                values.append(struct.unpack_from(fmt, data, pos)[0])
                pos += struct.calcsize(fmt)
            elif kind in (b"S", b"R"):
                length = struct.unpack_from("<I", data, pos)[0]
                pos += 4
                values.append(bytes(data[pos:pos + length]))
                pos += length
            elif kind in _FBX_ARRAYS:
                length, encoding, byte_len = struct.unpack_from("<III", data, pos)
                pos += 12
                if arrays:
                    raw = bytes(data[pos:pos + byte_len])
                    if encoding == 1:
                        raw = zlib.decompress(raw)
                    values.append(struct.unpack(f"<{length}{_FBX_ARRAYS[kind]}", raw))
                else:
                    values.append(None)
                pos += byte_len
            else:
                raise FbxReadError("the file contains an unknown FBX property type")
        return values

    def properties70(self, pos, end):
        result = {}
        for name, count, props_pos, kids_pos, node_end in self.children(pos, end):
            if name != b"Properties70":
                continue
            for p_name, p_count, p_pos, _kids, _end in self.children(kids_pos, node_end):
                if p_name == b"P":
                    values = self.props(p_pos, p_count)
                    if values and isinstance(values[0], bytes):
                        result[values[0]] = values[4:]
        return result


def read_fbx_info(filepath):
    """Read frame rate, takes, bones and skin count from a binary FBX file."""
    try:
        with open(filepath, "rb") as handle:
            try:
                data = mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)
            except ValueError:
                raise FbxReadError("the file is empty")
            try:
                return _read_fbx_info(data)
            finally:
                data.close()
    except FbxReadError:
        raise
    except OSError as exc:
        raise FbxReadError(f"the file cannot be opened ({exc.strerror or exc})")
    except (struct.error, zlib.error, IndexError, ValueError, OverflowError):
        raise FbxReadError("the file is truncated or corrupt")


def _read_fbx_info(data):
    reader = _FbxReader(data)
    info = FbxInfo()
    info.version = reader.version
    ktime = FBX_KTIME_V8 if reader.version >= 8000 else FBX_KTIME_V7

    settings = {}
    models = {}       # id -> (name, type)
    stacks = {}       # id -> (name, properties)
    layers = set()
    curve_nodes = set()
    curves = {}       # id -> (key_count, has_motion, first_time, last_time)
    links = []        # (kind, child, parent)

    for name, _count, _props_pos, kids_pos, node_end in reader.children(27, reader.size):
        if name == b"GlobalSettings":
            settings = reader.properties70(kids_pos, node_end)
        elif name == b"Objects":
            for o_name, o_count, o_pos, o_kids, o_end in reader.children(kids_pos, node_end):
                if o_name not in (b"Model", b"Deformer", b"Geometry", b"AnimationStack",
                                  b"AnimationLayer", b"AnimationCurveNode", b"AnimationCurve"):
                    continue
                values = reader.props(o_pos, o_count)
                if len(values) < 3 or not isinstance(values[0], int):
                    continue
                uid = values[0]
                kind = values[2].decode("utf-8", "replace") if isinstance(values[2], bytes) else ""
                if o_name == b"Model":
                    models[uid] = (_fbx_text(values[1]), kind)
                elif o_name == b"Deformer":
                    info.skin_count += kind == "Skin"
                elif o_name == b"Geometry":
                    info.mesh_count += kind == "Mesh"
                elif o_name == b"AnimationStack":
                    stacks[uid] = (_fbx_text(values[1]), reader.properties70(o_kids, o_end))
                elif o_name == b"AnimationLayer":
                    layers.add(uid)
                elif o_name == b"AnimationCurveNode":
                    curve_nodes.add(uid)
                else:
                    times, key_values = (), ()
                    for c_name, c_count, c_pos, _k, _e in reader.children(o_kids, o_end):
                        if c_name == b"KeyTime":
                            times = reader.props(c_pos, c_count, arrays=True)[0] or ()
                        elif c_name == b"KeyValueFloat":
                            key_values = reader.props(c_pos, c_count, arrays=True)[0] or ()
                    moving = bool(key_values) and (max(key_values) - min(key_values)) > 1e-6
                    curves[uid] = (len(times), moving,
                                   times[0] if times else 0, times[-1] if times else 0)
        elif name == b"Connections":
            for c_name, c_count, c_pos, _k, _e in reader.children(kids_pos, node_end):
                if c_name == b"C":
                    values = reader.props(c_pos, c_count)
                    if len(values) >= 3 and isinstance(values[0], bytes):
                        links.append((values[0], values[1], values[2]))

    # Frame rate.
    time_mode = settings.get(b"TimeMode", [None])[0]
    custom = settings.get(b"CustomFrameRate", [25.0])[0]
    fps = FBX_TIME_MODES.get(time_mode, custom)
    info.fps = float(fps) if isinstance(fps, (int, float)) and fps > 0 else 25.0

    # Skeleton.
    model_parent = {}
    layer_stack = {}
    node_layer = {}
    node_model = {}
    curve_node = {}
    for kind, child, parent in links:
        if child in models and parent in models and kind == b"OO":
            model_parent[child] = parent
        elif child in layers and parent in stacks:
            layer_stack[child] = parent
        elif child in curve_nodes and parent in layers:
            node_layer[child] = parent
        elif child in curve_nodes and parent in models:
            node_model[child] = parent
        elif child in curves and parent in curve_nodes:
            curve_node.setdefault(child, parent)
    for uid, (model_name, kind) in models.items():
        if kind in FBX_BONE_TYPES:
            parent = model_parent.get(uid)
            parent_bone = models[parent][0] if parent in models and models[parent][1] in FBX_BONE_TYPES else None
            info.bones[model_name] = parent_bone

    # Takes.
    takes = {uid: FbxTake(stack_name) for uid, (stack_name, _props) in stacks.items()}
    spans = {}
    for curve_id, (key_count, moving, first, last) in curves.items():
        node = curve_node.get(curve_id)
        stack = layer_stack.get(node_layer.get(node))
        take = takes.get(stack)
        if take is None or key_count == 0:
            continue
        take.curve_count += 1
        take.key_count += key_count
        take.has_motion = take.has_motion or moving
        model = node_model.get(node)
        if model in models:
            take.animated_nodes.add(models[model][0])
        low, high = spans.get(stack, (first, last))
        spans[stack] = (min(low, first), max(high, last))
    for uid, take in takes.items():
        props = stacks[uid][1]
        start = props.get(b"LocalStart", [None])[0]
        stop = props.get(b"LocalStop", [None])[0]
        if isinstance(start, int) and isinstance(stop, int) and stop > start:
            take.duration = (stop - start) / ktime
        elif uid in spans:
            take.duration = (spans[uid][1] - spans[uid][0]) / ktime
        info.takes.append(take)
    return info


# -----------------------------------------------------------------------------
# Paths and names (no scene access)
# -----------------------------------------------------------------------------

def clean_path(path):
    """Resolve Blender-relative paths, strip quotes and normalise."""
    if not path:
        return ""
    value = str(path).strip().strip('"').strip("'").strip()
    if not value:
        return ""
    return os.path.normpath(bpy.path.abspath(value))


def path_key(path):
    """Canonical key: the same file always gives the same key."""
    value = clean_path(path)
    if not value:
        return ""
    return os.path.normcase(os.path.realpath(value))


def has_fbx_extension(path):
    return str(path).lower().endswith(".fbx")


def take_name_from_path(filepath):
    """The take name is the source file name without its extension."""
    name = os.path.splitext(os.path.basename(filepath))[0].strip()
    name = name.replace("\x00", "").replace("\x01", "")
    return name or "Animation"


def fit_take_name(name):
    """Shorten a name to what an NLA strip (and so an FBX take) can hold."""
    encoded = name.encode("utf-8")
    if len(encoded) <= MAX_TAKE_NAME_BYTES:
        return name
    return encoded[:MAX_TAKE_NAME_BYTES].decode("utf-8", "ignore").rstrip()


def unique_take_name(name, used_keys):
    """First file keeps its name; later clashes get _02, _03, ... (case-insensitive)."""
    candidate = fit_take_name(name)
    index = 1
    while candidate.casefold() in used_keys:
        index += 1
        suffix = f"_{index:02d}"
        room = MAX_TAKE_NAME_BYTES - len(suffix.encode("utf-8"))
        candidate = name.encode("utf-8")[:room].decode("utf-8", "ignore").rstrip() + suffix
    used_keys.add(candidate.casefold())
    return candidate


def format_seconds(seconds):
    return f"{seconds:.2f} s"


# -----------------------------------------------------------------------------
# Report
# -----------------------------------------------------------------------------

class MergeAbort(Exception):
    """Stops the run with a message for the artist (not a bug)."""


class Report:
    """Collects everything one run has to tell the artist."""

    def __init__(self, title):
        self.title = title
        self.lines = []          # (level, text); level in INFO, OK, WARNING, ERROR
        self.accepted = []       # dicts: name, source, frames, fps, duration
        self.skipped = []        # dicts: source, reason
        self.output_path = ""
        self.status = "RUNNING"  # OK, WARNING, FAILED
        self.summary = ""
        self.verification = {}

    def add(self, level, text):
        self.lines.append((level, text))
        print(f"[{ADDON_LABEL} | {STUDIO_NAME}] {level}: {text}")

    def info(self, text):
        self.add("INFO", text)

    def ok(self, text):
        self.add("OK", text)

    def warn(self, text):
        self.add("WARNING", text)

    def error(self, text):
        self.add("ERROR", text)

    def skip(self, source, reason):
        self.skipped.append({"source": source, "reason": reason})
        self.add("WARNING", f"SKIPPED {os.path.basename(source)}: {reason}")

    @property
    def warning_count(self):
        return sum(1 for level, _text in self.lines if level == "WARNING")

    def as_text(self):
        rows = [f"{ADDON_LABEL} {ADDON_VERSION} - {STUDIO_NAME} ({STUDIO_URL})",
                f"{self.title}: {self.summary}", ""]
        rows += [f"[{level}] {text}" for level, text in self.lines]
        return "\n".join(rows)


def redraw_ui(context):
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            area.tag_redraw()


def store_report(settings, report):
    """Copy a finished report into the scene settings so the panel can show it."""
    global LAST_RESULT
    LAST_RESULT = report
    settings.report_lines.clear()
    for level, text in report.lines:
        line = settings.report_lines.add()
        line.level = level
        line.text = text
    settings.report_title = report.title
    settings.report_summary = report.summary
    settings.report_status = report.status
    settings.report_output = report.output_path


# -----------------------------------------------------------------------------
# Pre-flight checks (files only, nothing is imported)
# -----------------------------------------------------------------------------

class Job:
    def __init__(self):
        self.base_path = ""
        self.base_info = None
        self.output_path = ""
        self.clips = []  # dicts: path, info


def preflight(settings, report, check_output=True, overwrite=False):
    """Check every input file. Returns a Job, or None when the run cannot start."""
    job = Job()
    fatal = False

    # Base character.
    base = clean_path(settings.tpose_fbx)
    if not base:
        report.error("Choose the skinned T-pose character FBX first.")
        fatal = True
    elif not os.path.isfile(base):
        report.error(f"Character FBX not found: {base}")
        fatal = True
    elif not has_fbx_extension(base):
        report.error("The character file must be an .fbx file.")
        fatal = True
    else:
        try:
            info = read_fbx_info(base)
        except FbxReadError as exc:
            report.error(f"Character FBX cannot be used: {exc}.")
            fatal = True
        else:
            if not info.bones:
                report.error("The character FBX has no skeleton (no bones were found).")
                fatal = True
            elif not info.skin_count:
                report.error("The character FBX has no skinned mesh. Use the FBX that holds "
                             "the mesh and its skin weights, not an animation-only file.")
                fatal = True
            else:
                job.base_path = base
                job.base_info = info
                report.ok(f"Character: {os.path.basename(base)} - {len(info.bones)} bones, "
                          f"{info.skin_count} skinned mesh(es).")

    # Animation list.
    entries = [clean_path(item.filepath) for item in settings.animations if item.filepath.strip()]
    if not entries:
        report.error("Add at least one animation FBX.")
        fatal = True
    base_key = path_key(base) if base else ""
    seen = set()
    for path in entries:
        key = path_key(path)
        if key in seen:
            report.warn(f"Listed twice, used once: {os.path.basename(path)}")
            continue
        seen.add(key)
        if key == base_key:
            report.skip(path, "this is the character file, not an animation")
            continue
        if not os.path.isfile(path):
            report.skip(path, f"file not found ({path})")
            continue
        if not has_fbx_extension(path):
            report.skip(path, "not an .fbx file")
            continue
        try:
            info = read_fbx_info(path)
        except FbxReadError as exc:
            report.skip(path, str(exc))
            continue
        keyed = info.keyed_takes
        if not keyed:
            report.skip(path, "no animation keys were found in this file")
            continue
        if len(keyed) > 1:
            names = ", ".join(take.name for take in keyed[:6])
            report.skip(path, f"the file holds {len(keyed)} takes ({names}). Export one take "
                              "per FBX so each take can be named after its file")
            continue
        if not info.bones:
            report.skip(path, "no skeleton was found in this file")
            continue
        if job.base_info is not None:
            unknown = sorted(name for name in keyed[0].animated_nodes
                             if name in info.bones and name not in job.base_info.bones)
            if unknown and settings.strict_rig_check:
                shown = ", ".join(unknown[:5]) + (" ..." if len(unknown) > 5 else "")
                report.skip(path, f"{len(unknown)} animated bone(s) do not exist on the "
                                  f"character ({shown})")
                continue
            if unknown:
                report.warn(f"{os.path.basename(path)}: {len(unknown)} animated bone(s) do not "
                            "exist on the character and will be ignored.")
        job.clips.append({"path": path, "info": info})

    if entries and not job.clips:
        report.error("None of the listed animation files can be used.")
        fatal = True

    # Output.
    if check_output:
        output = clean_path(settings.output_fbx)
        output_key = path_key(output) if output else ""
        if not output:
            report.error("Choose where to save the output FBX.")
            fatal = True
        elif not has_fbx_extension(output):
            report.error("The output file name must end in .fbx.")
            fatal = True
        elif output_key == base_key or output_key in seen:
            report.error("The output would overwrite one of the input files. Choose a different name.")
            fatal = True
        elif os.path.isdir(output):
            report.error("The output path is a folder. Add a file name ending in .fbx.")
            fatal = True
        elif os.path.exists(output) and not overwrite:
            report.error(f"The output file already exists: {output}. Confirm overwriting it, "
                         "or choose a different name.")
            fatal = True
        else:
            job.output_path = output

    return None if fatal else job


# -----------------------------------------------------------------------------
# Blender data helpers
# -----------------------------------------------------------------------------

DATA_COLLECTIONS = (
    "objects", "meshes", "armatures", "materials", "images", "textures", "actions",
    "collections", "cameras", "lights", "curves", "node_groups",
)


def snapshot_data():
    return {name: {block.as_pointer() for block in getattr(bpy.data, name)}
            for name in DATA_COLLECTIONS}


def new_data_since(snapshot, only=None):
    found = []
    for name in (only or DATA_COLLECTIONS):
        known = snapshot[name]
        found.extend(block for block in getattr(bpy.data, name) if block.as_pointer() not in known)
    return found


def remove_data_since(snapshot, keep=()):
    """Delete every datablock created after `snapshot`, except the ones in `keep`."""
    keep_pointers = {block.as_pointer() for block in keep}
    objects = [block for block in new_data_since(snapshot, ("objects",))
               if block.as_pointer() not in keep_pointers]
    if objects:
        bpy.data.batch_remove(objects)
    rest = [block for block in new_data_since(snapshot) if block.as_pointer() not in keep_pointers]
    if rest:
        bpy.data.batch_remove(rest)


def remove_previous_result(context):
    """Remove what an earlier run left for review. Only tagged data is touched."""
    result_scenes = [scene for scene in bpy.data.scenes if scene.get(OWNED_TAG)]
    for scene in result_scenes:
        if context.window and context.window.scene == scene:
            fallback = scene.gcaio_source_scene
            if fallback is None or fallback == scene:
                fallback = next((s for s in bpy.data.scenes if not s.get(OWNED_TAG)), None)
            if fallback is None:
                fallback = bpy.data.scenes.new("Scene")
            context.window.scene = fallback
        if any(not obj.get(OWNED_TAG) for obj in scene.objects):
            # The artist added their own objects to the review scene: keep the scene.
            del scene[OWNED_TAG]
            scene.gcaio_source_scene = None
        else:
            bpy.data.scenes.remove(scene)
    owned = []
    for name in DATA_COLLECTIONS:
        owned.extend(block for block in getattr(bpy.data, name) if block.get(OWNED_TAG))
    owned_objects = [block for block in owned if isinstance(block, bpy.types.Object)]
    if owned_objects:
        bpy.data.batch_remove(owned_objects)
    owned = []
    for name in DATA_COLLECTIONS:
        owned.extend(block for block in getattr(bpy.data, name) if block.get(OWNED_TAG))
    if owned:
        bpy.data.batch_remove(owned)


def import_fbx(filepath, use_anim):
    if not hasattr(bpy.ops.import_scene, "fbx"):
        raise MergeAbort("Blender's FBX importer is not available. Enable the FBX add-on "
                         "in Preferences and try again.")
    try:
        result = bpy.ops.import_scene.fbx(filepath=filepath, use_anim=use_anim)
    except RuntimeError as exc:
        raise RuntimeError(f"Blender could not import the file ({str(exc).strip()})")
    if "FINISHED" not in result:
        raise RuntimeError("Blender could not import the file")
    bpy.context.view_layer.update()


def skinned_meshes(objects, armature):
    return [obj for obj in objects if obj.type == 'MESH' and any(
        modifier.type == 'ARMATURE' and modifier.object == armature for modifier in obj.modifiers)]


def choose_main_armature(objects):
    """The armature that deforms the most meshes; ties go to the one with more bones."""
    armatures = [obj for obj in objects if obj.type == 'ARMATURE']
    if not armatures:
        return None
    return max(armatures, key=lambda arm: (len(skinned_meshes(objects, arm)), len(arm.data.bones)))


def choose_source_armature(objects, main_armature):
    """The imported armature that animates and shares the most bones with the character."""
    armatures = [obj for obj in objects if obj.type == 'ARMATURE']
    if not armatures:
        return None
    main_names = {bone.name for bone in main_armature.data.bones}

    def score(arm):
        names = {bone.name for bone in arm.data.bones}
        animated = bool(arm.animation_data and arm.animation_data.action)
        return (int(animated), len(names & main_names), -len(names - main_names))

    return max(armatures, key=score)


_BONE_PATH = re.compile(r'^pose\.bones\["(.*)"\]\.')


def slot_fcurves(action, slot):
    channelbag = anim_utils.action_get_channelbag_for_slot(action, slot)
    return list(channelbag.fcurves) if channelbag else []


def animated_bone_names(fcurves):
    names = set()
    for fcurve in fcurves:
        match = _BONE_PATH.match(fcurve.data_path)
        if match:
            names.add(bpy.utils.unescape_identifier(match.group(1)))
    return names


def fcurve_moves(fcurve):
    points = fcurve.keyframe_points
    if len(points) < 2:
        return False
    values = [0.0] * (len(points) * 2)
    points.foreach_get("co", values)
    heights = values[1::2]
    return max(heights) - min(heights) > 1e-6


def fcurves_have_motion(fcurves):
    return any(fcurve_moves(fcurve) for fcurve in fcurves)


def bones_with_moving_location(fcurves):
    names = set()
    for fcurve in fcurves:
        match = _BONE_PATH.match(fcurve.data_path)
        if match and fcurve.data_path.endswith(".location") and fcurve_moves(fcurve):
            names.add(bpy.utils.unescape_identifier(match.group(1)))
    return names


def retime_fcurves(fcurves, ratio, origin=1.0):
    """Scale key times around `origin` so the clip keeps its length in seconds."""
    for fcurve in fcurves:
        points = fcurve.keyframe_points
        count = len(points)
        if not count:
            continue
        for attribute in ("co", "handle_left", "handle_right"):
            values = [0.0] * (count * 2)
            points.foreach_get(attribute, values)
            values[0::2] = [(x - origin) * ratio + origin for x in values[0::2]]
            points.foreach_set(attribute, values)
        fcurve.update()


def rig_size(armature):
    heads = [bone.head_local for bone in armature.data.bones]
    if not heads:
        return 1.0
    size = max(max(head[axis] for head in heads) - min(head[axis] for head in heads)
               for axis in range(3))
    return size if size > 1e-9 else 1.0


def compare_rigs(main_armature, source_armature, fcurves):
    """Compare a clip's skeleton with the character's.

    Returns (problems, notes, rest_differences). Problems make the clip unusable
    (it is skipped unless the artist turned the check off). Notes are worth a
    warning. Rest differences are bones stored in another rest pose: those clips
    are rebuilt from their absolute bone transforms, see rebake_action().
    """
    problems = []
    notes = []
    animated_bones = animated_bone_names(fcurves)
    sliding = bones_with_moving_location(fcurves)
    main_bones = main_armature.data.bones
    source_bones = source_armature.data.bones

    missing = sorted(name for name in animated_bones if name not in main_bones)
    if missing:
        shown = ", ".join(missing[:5]) + (" ..." if len(missing) > 5 else "")
        problems.append(f"{len(missing)} animated bone(s) do not exist on the character ({shown})")

    shared = [bone for bone in source_bones if bone.name in main_bones]
    if not shared:
        problems.append("no bone names match the character")
        return problems, notes, []

    hierarchy = [bone.name for bone in shared
                 if (bone.parent.name if bone.parent else None)
                 != (main_bones[bone.name].parent.name if main_bones[bone.name].parent else None)]
    if hierarchy:
        shown = ", ".join(hierarchy[:5]) + (" ..." if len(hierarchy) > 5 else "")
        problems.append(f"{len(hierarchy)} bone(s) have a different parent ({shown})")

    main_scale = main_armature.matrix_world.to_scale()
    source_scale = source_armature.matrix_world.to_scale()
    if any(abs(a - b) > SCALE_TOLERANCE * max(abs(a), abs(b), 1e-9)
           for a, b in zip(main_scale, source_scale)):
        problems.append(
            f"the skeleton scale differs (character {main_scale[0]:.4g}, clip {source_scale[0]:.4g}); "
            "export both files with the same units")
    angle = main_armature.matrix_world.to_quaternion().rotation_difference(
        source_armature.matrix_world.to_quaternion()).angle
    if math.degrees(angle) > REST_ANGLE_TOLERANCE_DEG:
        problems.append("the skeleton root is rotated differently (different up-axis or export settings)")

    # The distance from a bone to its parent does not depend on the pose, so it shows a
    # differently proportioned skeleton even when the clip is saved in another rest pose.
    # Bones whose position is animated (hips, root motion) cannot be judged this way.
    size = rig_size(main_armature)
    proportions = []
    rest = []
    for bone in shared:
        other = main_bones[bone.name]
        if bone.parent and other.parent and bone.name not in hierarchy and bone.name not in sliding:
            length = (bone.head_local - bone.parent.head_local).length
            other_length = (other.head_local - other.parent.head_local).length
            if abs(length - other_length) > REST_OFFSET_TOLERANCE * size:
                proportions.append(bone.name)
        turn = bone.matrix_local.to_quaternion().rotation_difference(other.matrix_local.to_quaternion()).angle
        offset = (bone.matrix_local.to_translation() - other.matrix_local.to_translation()).length
        if math.degrees(turn) > REST_ANGLE_TOLERANCE_DEG or offset > REST_OFFSET_TOLERANCE * size:
            rest.append(bone.name)
    if len(proportions) == 1:
        # One bone held away from its rest position is normal (lowered hips in a sitting pose).
        notes.append(f"'{proportions[0]}' stays at a different distance from its parent than on "
                     "the character for the whole clip")
    elif proportions:
        shown = ", ".join(proportions[:5]) + (" ..." if len(proportions) > 5 else "")
        problems.append(f"the skeleton proportions differ on {len(proportions)} bone(s) ({shown})")
    return problems, notes, rest


def _write_keys(fcurve, frames, values):
    points = fcurve.keyframe_points
    points.add(len(frames))
    flat = [0.0] * (len(frames) * 2)
    flat[0::2] = frames
    flat[1::2] = values
    points.foreach_set("co", flat)
    for point in points:
        point.interpolation = 'LINEAR'
    fcurve.update()


def _bones_parent_first(armature):
    ordered = []

    def visit(bone):
        ordered.append(bone)
        for child in bone.children:
            visit(child)

    for bone in armature.data.bones:
        if bone.parent is None:
            visit(bone)
    return ordered


def rebake_action(scene, source, armature, action, slot, ratio):
    """Rebuild a clip on the character from the source skeleton's absolute bone transforms.

    An animation-only FBX has no bind pose, so Blender takes the pose the file was
    saved in as its rest pose. Copying such an Action onto the character would offset
    every bone. Instead the posed bone matrices are sampled once per output frame and
    converted to the character's own rest pose, which reproduces the same motion.
    `ratio` is output FPS / source FPS, so this also resamples the clip.
    """
    first, last = (float(value) for value in action.frame_range)
    count = max(1, math.ceil((last - first) * ratio - 1e-6)) + 1
    bones = _bones_parent_first(armature)
    rest = {bone.name: bone.matrix_local.copy() for bone in bones}
    # Rest matrix relative to the parent's rest matrix.
    local_rest = {bone.name: (rest[bone.parent.name].inverted() @ rest[bone.name]) if bone.parent
                  else rest[bone.name] for bone in bones}
    source_pose = source.pose.bones
    tracks = {bone.name: ([], [], []) for bone in bones if bone.name in source_pose}
    previous = {}
    for index in range(count):
        frame = first + index / ratio
        whole = math.floor(frame + 1e-6)
        fraction = frame - whole
        scene.frame_set(whole, subframe=fraction if fraction > 1e-6 else 0.0)
        posed = {}
        for bone in bones:
            name = bone.name
            parent_matrix = posed[bone.parent.name] if bone.parent else None
            if name not in tracks:
                # Not in the clip: stays in its rest position relative to its parent.
                posed[name] = parent_matrix @ local_rest[name] if bone.parent else rest[name]
                continue
            matrix = source_pose[name].matrix.copy()
            posed[name] = matrix
            if bone.parent:
                basis = local_rest[name].inverted() @ parent_matrix.inverted() @ matrix
            else:
                basis = rest[name].inverted() @ matrix
            location, rotation, scale = basis.decompose()
            if name in previous and rotation.dot(previous[name]) < 0.0:
                rotation.negate()
            previous[name] = rotation
            tracks[name][0].append(location)
            tracks[name][1].append(rotation)
            tracks[name][2].append(scale)

    frames = [1.0 + index for index in range(count)]
    rebuilt = bpy.data.actions.new(action.name)
    rebuilt_slot = rebuilt.slots.new('OBJECT', "Slot")
    channelbag = anim_utils.action_ensure_channelbag_for_slot(rebuilt, rebuilt_slot)
    for name, values in tracks.items():
        armature.pose.bones[name].rotation_mode = 'QUATERNION'
        base = f'pose.bones["{bpy.utils.escape_identifier(name)}"].'
        for prop, samples in zip(("location", "rotation_quaternion", "scale"), values):
            for axis in range(len(samples[0])):
                fcurve = channelbag.fcurves.new(base + prop, index=axis, group_name=name)
                _write_keys(fcurve, frames, [sample[axis] for sample in samples])
    # Animation on the armature object itself is carried over unchanged, resampled.
    for fcurve in slot_fcurves(action, slot):
        if _BONE_PATH.match(fcurve.data_path):
            continue
        copy = channelbag.fcurves.new(fcurve.data_path, index=fcurve.array_index)
        _write_keys(copy, frames, [fcurve.evaluate(first + index / ratio) for index in range(count)])
    scene.frame_set(1)
    return rebuilt, rebuilt_slot


def add_take_strip(track, action, slot, name, start_frame):
    """One non-repeating strip that plays the whole Action once."""
    first, last = (float(value) for value in action.frame_range)
    length = max(1, math.ceil(last - first - 1e-6))
    strip = track.strips.new(name, int(start_frame), action)
    strip.name = name
    strip.action_slot = slot
    if strip.action_slot is None:
        raise RuntimeError("the animation could not be bound to the character's armature")
    strip.repeat = 1.0
    strip.scale = 1.0
    strip.use_reverse = False
    strip.use_animated_time = False
    strip.use_animated_influence = False
    strip.use_sync_length = False
    strip.action_frame_start = first
    strip.action_frame_end = first + length
    strip.frame_start = float(start_frame)
    strip.frame_end = float(start_frame + length)
    strip.blend_type = 'REPLACE'
    strip.extrapolation = 'NOTHING'
    strip.use_auto_blend = False
    strip.blend_in = 0.0
    strip.blend_out = 0.0
    strip.influence = 1.0
    strip.mute = False
    return strip, length


# -----------------------------------------------------------------------------
# Merge and export
# -----------------------------------------------------------------------------

def import_base_character(job, report, before):
    import_fbx(job.base_path, use_anim=False)
    objects = new_data_since(before, ("objects",))
    armature = choose_main_armature(objects)
    if armature is None:
        raise MergeAbort("Blender found no armature in the character FBX.")
    meshes = skinned_meshes(objects, armature)
    if not meshes:
        raise MergeAbort("Blender found no mesh skinned to the character's armature.")
    for obj in objects:
        obj.animation_data_clear()
        if re.search(r"\.\d{3}$", obj.name):
            report.warn(f"'{obj.name[:-4]}' already exists in this .blend, so the character "
                        f"object is exported as '{obj.name}'. Use a new, empty Blender file "
                        "to keep the original node names.")
    report.info(f"Imported character: armature '{armature.name}' ({len(armature.data.bones)} bones), "
                f"{len(meshes)} skinned mesh(es), {len(objects)} object(s).")
    return armature, meshes, objects


def import_clip(context, clip, armature, settings, report, state):
    """Import one animation FBX. Returns (action, slot, fps) or None when skipped."""
    path = clip["path"]
    scene = context.scene
    before = snapshot_data()
    keep = []
    try:
        try:
            import_fbx(path, use_anim=True)
        except RuntimeError as exc:
            report.skip(path, str(exc))
            return None

        fps = scene.render.fps / scene.render.fps_base
        objects = new_data_since(before, ("objects",))
        source = choose_source_armature(objects, armature)
        if source is None:
            report.skip(path, "Blender found no skeleton in this file")
            return None
        animation = source.animation_data
        action = animation.action if animation else None
        slot = animation.action_slot if animation else None
        if action is None or slot is None:
            report.skip(path, "Blender found no animation on the skeleton in this file")
            return None
        fcurves = slot_fcurves(action, slot)
        if not fcurves:
            report.skip(path, "the animation has no channels")
            return None

        problems, notes, rest_differences = compare_rigs(armature, source, fcurves)
        if problems and settings.strict_rig_check:
            report.skip(path, "; ".join(problems))
            return None
        for note in notes:
            report.warn(f"{os.path.basename(path)}: {note}.")
        for problem in problems:
            report.warn(f"{os.path.basename(path)}: {problem}. The motion may be wrong.")

        if state["fps"] is None:
            state["fps"] = (scene.render.fps, scene.render.fps_base, fps)
            report.info(f"Output frame rate: {fps:g} FPS (from {os.path.basename(path)}).")
        target = state["fps"][2]
        resample = abs(fps - target) > FPS_TOLERANCE
        if resample and settings.fps_policy == 'SKIP':
            report.skip(path, f"frame rate is {fps:g} FPS but the output is {target:g} FPS")
            return None
        if not fcurves_have_motion(fcurves):
            report.warn(f"{os.path.basename(path)}: nothing moves in this clip (a held pose).")
        if rest_differences:
            action, slot = rebake_action(scene, source, armature, action, slot, target / fps)
            report.info(f"{os.path.basename(path)}: saved in a different rest pose "
                        f"({len(rest_differences)} bone(s)); the motion was rebuilt on the "
                        "character's rest pose.")
        elif resample:
            retime_fcurves(fcurves, target / fps)
        if resample:
            report.warn(f"{os.path.basename(path)}: resampled from {fps:g} to {target:g} FPS. "
                        "Its length in seconds is kept.")

        keep.append(action)
        return action, slot, fps
    finally:
        # Remove the temporary skeleton and everything else this import created.
        remove_data_since(before, keep=keep)
        if state["fps"] is not None:
            scene.render.fps = state["fps"][0]
            scene.render.fps_base = state["fps"][1]


def export_fbx(filepath, settings):
    if not hasattr(bpy.ops.export_scene, "fbx"):
        raise MergeAbort("Blender's FBX exporter is not available. Enable the FBX add-on "
                         "in Preferences and try again.")
    result = bpy.ops.export_scene.fbx(
        filepath=filepath,
        check_existing=False,
        use_selection=False,
        use_visible=False,
        use_active_collection=False,
        object_types={'ARMATURE', 'MESH', 'EMPTY'},
        add_leaf_bones=settings.add_leaf_bones,
        bake_anim=True,
        bake_anim_use_all_bones=settings.key_all_bones,
        bake_anim_use_nla_strips=True,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        # Z up, like 3ds Max. Every take keys the armature object; in a Y-up file
        # those keys replace the rotation 3ds Max adds to turn the file upright, and
        # the character would lie on its back. A Z-up file needs no such rotation.
        axis_up='Z',
        axis_forward='Y',
        # Store the textures inside the FBX. Characters from Mixamo and similar
        # tools carry their textures inside the file; a path to them would point
        # to a folder that does not exist on this computer.
        path_mode='COPY',
        embed_textures=True,
        use_custom_props=False,
    )
    if "FINISHED" not in result:
        raise MergeAbort("Blender's FBX exporter did not finish.")
    if not os.path.isfile(filepath) or os.path.getsize(filepath) == 0:
        raise MergeAbort("Blender's FBX exporter reported success but wrote no file.")


def verify_output(filepath, expected, bone_count, skin_count, fps, report):
    """Read the written FBX back and compare it with what was meant to be written."""
    try:
        info = read_fbx_info(filepath)
    except FbxReadError as exc:
        report.error(f"The written file cannot be read back: {exc}.")
        return False
    passed = True
    written = [take.name for take in info.takes]
    wanted = [item["name"] for item in expected]
    report.verification = {
        "takes": written,
        "bones": len(info.bones),
        "skins": info.skin_count,
        "fps": info.fps,
    }
    if sorted(written) != sorted(wanted):
        missing = sorted(set(wanted) - set(written))
        extra = sorted(set(written) - set(wanted))
        report.error(f"Take list mismatch. Missing: {missing or 'none'}; unexpected: {extra or 'none'}.")
        passed = False
    if len(written) != len(set(written)):
        report.error("The file contains duplicate take names.")
        passed = False
    by_name = {take.name: take for take in info.takes}
    for item in expected:
        take = by_name.get(item["name"])
        if take is None:
            continue
        if take.curve_count == 0:
            report.error(f"Take '{take.name}' holds no animation curves.")
            passed = False
        if abs(take.duration - item["duration"]) > 0.5 / fps + 1e-6:
            report.error(f"Take '{take.name}' is {format_seconds(take.duration)} long, "
                         f"expected {format_seconds(item['duration'])}.")
            passed = False
    if len(info.bones) < bone_count:
        report.error(f"The file holds {len(info.bones)} bones, expected {bone_count}.")
        passed = False
    if info.skin_count < skin_count:
        report.error(f"The file holds {info.skin_count} skinned mesh(es), expected {skin_count}.")
        passed = False
    if passed:
        report.ok(f"Verified the written file: {len(written)} take(s), {len(info.bones)} bones, "
                  f"{info.skin_count} skinned mesh(es), {info.fps:g} FPS.")
    return passed


def run_merge(context, settings, report, overwrite=False):
    """The whole job. Returns True when a verified FBX was written."""
    job = preflight(settings, report, check_output=True, overwrite=overwrite)
    if job is None:
        return False
    window = context.window
    if window is None:
        raise MergeAbort("No Blender window is available to run the merge in.")

    remove_previous_result(context)
    original_scene = window.scene
    before = snapshot_data()
    work_scene = bpy.data.scenes.new(WORK_SCENE_NAME)
    temp_path = os.path.splitext(job.output_path)[0] + TEMP_SUFFIX
    succeeded = False
    wm = context.window_manager
    wm.progress_begin(0, len(job.clips) + 2)
    try:
        window.scene = work_scene
        armature, meshes, base_objects = import_base_character(job, report, before)

        animation = armature.animation_data_create()
        track = animation.nla_tracks.new()
        track.name = NLA_TRACK_NAME

        state = {"fps": None}
        used_names = set()
        cursor = 1
        for index, clip in enumerate(job.clips):
            wm.progress_update(index + 1)
            path = clip["path"]
            imported = import_clip(context, clip, armature, settings, report, state)
            if imported is None:
                continue
            action, slot, source_fps = imported
            wanted = take_name_from_path(path)
            name = unique_take_name(wanted, used_names)
            if name != wanted:
                report.warn(f"{os.path.basename(path)}: the take is named '{name}' "
                            f"(the name '{wanted}' is too long or already used).")
            action.name = name
            action.use_fake_user = False
            try:
                strip, length = add_take_strip(track, action, slot, name, cursor)
            except Exception as exc:
                used_names.discard(name.casefold())
                bpy.data.actions.remove(action)
                report.skip(path, str(exc))
                continue
            if strip.name != name:
                # Blender changed the name; the exporter would write the changed one.
                used_names.discard(name.casefold())
                track.strips.remove(strip)
                bpy.data.actions.remove(action)
                report.skip(path, f"Blender cannot store the take name '{name}'")
                continue
            target_fps = state["fps"][2]
            report.accepted.append({
                "name": name, "source": path, "frames": length, "fps": target_fps,
                "source_fps": source_fps, "duration": length / target_fps,
                "start": cursor,
            })
            report.ok(f"Take '{name}': {length} frames, {format_seconds(length / target_fps)}.")
            cursor += length + settings.nla_gap_frames + 1

        if not report.accepted:
            raise MergeAbort("No animation could be used, so no file was written. "
                             "See the messages above for the reason each clip was skipped.")

        animation.action = None
        work_scene.render.fps = state["fps"][0]
        work_scene.render.fps_base = state["fps"][1]
        work_scene.frame_start = 1
        work_scene.frame_end = max(2, cursor - settings.nla_gap_frames - 1)
        work_scene.frame_set(1)

        wm.progress_update(len(job.clips) + 1)
        os.makedirs(os.path.dirname(job.output_path) or ".", exist_ok=True)
        export_fbx(temp_path, settings)
        if not verify_output(temp_path, report.accepted, len(armature.data.bones),
                             len(meshes), state["fps"][2], report):
            raise MergeAbort("The exported file failed verification and was discarded. "
                             "The output path was left untouched.")
        os.replace(temp_path, job.output_path)
        report.output_path = job.output_path
        report.ok(f"Saved: {job.output_path}")
        succeeded = True

        if settings.keep_result_scene:
            for block in new_data_since(before):
                block[OWNED_TAG] = True
            work_scene.name = RESULT_SCENE_NAME
            work_scene[OWNED_TAG] = True
            work_scene.gcaio_source_scene = original_scene
            context.view_layer.objects.active = armature
            report.info(f"The merged character is in the scene '{work_scene.name}' for review. "
                        "It is replaced on the next run.")
        return True
    finally:
        wm.progress_end()
        if os.path.isfile(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        if not (succeeded and settings.keep_result_scene):
            if original_scene and original_scene.name in bpy.data.scenes:
                window.scene = original_scene
            if work_scene.name in bpy.data.scenes:
                bpy.data.scenes.remove(work_scene)
            remove_data_since(before)


def finish_report(report, succeeded):
    accepted, skipped = len(report.accepted), len(report.skipped)
    if succeeded:
        report.status = "WARNING" if (skipped or report.warning_count) else "OK"
        report.summary = f"Exported {accepted} take(s), skipped {skipped}."
    else:
        report.status = "FAILED"
        report.summary = f"Nothing was exported ({skipped} clip(s) skipped)."


# -----------------------------------------------------------------------------
# Properties
# -----------------------------------------------------------------------------

def get_settings(context):
    """Settings live on the scene the artist works in, also while reviewing the result."""
    scene = context.scene
    source = scene.gcaio_source_scene
    return (source or scene).gcaio_settings


def _suggest_output(self, _context):
    base = clean_path(self.tpose_fbx)
    if base and has_fbx_extension(base) and not self.output_fbx.strip():
        self.output_fbx = os.path.splitext(base)[0] + "_All_Animations.fbx"


class GC_AIO_AnimationItem(PropertyGroup):
    filepath: StringProperty(
        name="Animation FBX",
        description="Animation FBX exported from the same skeleton as the character. "
                    "The file name (without .fbx) becomes the take name",
        subtype='FILE_PATH',
    )


class GC_AIO_ReportLine(PropertyGroup):
    level: StringProperty()
    text: StringProperty()


class GC_AIO_Settings(PropertyGroup):
    tpose_fbx: StringProperty(
        name="Character FBX",
        description="The skinned T-pose character: mesh, skin weights and skeleton. "
                    "This file is only read, never changed",
        subtype='FILE_PATH',
        update=_suggest_output,
    )
    output_fbx: StringProperty(
        name="Output FBX",
        description="Where to save the merged FBX (character plus all takes). "
                    "It must not be one of the input files",
        subtype='FILE_PATH',
    )
    animations: CollectionProperty(type=GC_AIO_AnimationItem)
    active_animation_index: IntProperty(
        name="Selected Animation",
        description="Animation FBX files to merge. Each file becomes one take",
    )

    strict_rig_check: BoolProperty(
        name="Skip Incompatible Clips",
        description="Skip a clip when its skeleton does not match the character (unknown bones, "
                    "different parents, proportions or scale). Turn off to merge it anyway with "
                    "a warning; the motion may then be wrong",
        default=True,
    )
    fps_policy: EnumProperty(
        name="Different Frame Rates",
        description="What to do with a clip whose frame rate differs from the first accepted clip",
        items=(
            ('RESAMPLE', "Resample", "Keep the clip's length in seconds and resample it to the "
                                     "output frame rate"),
            ('SKIP', "Skip", "Leave the clip out and report it"),
        ),
        default='RESAMPLE',
    )
    key_all_bones: BoolProperty(
        name="Key All Bones",
        description="Write keys for every bone in every take, including bones that do not move. "
                    "Recommended for 3ds Max and game engines",
        default=True,
    )
    add_leaf_bones: BoolProperty(
        name="Add Leaf Bones",
        description="Add an extra end bone to every bone chain. Leave off for game characters",
        default=False,
    )
    keep_result_scene: BoolProperty(
        name="Keep Result for Review",
        description="Keep the merged character in a separate scene so you can play the takes in "
                    "Blender. That scene is replaced on the next run. Your own scene is never changed",
        default=True,
    )
    nla_gap_frames: IntProperty(
        name="Preview Gap",
        description="Empty frames between clips on the review timeline. This does not change "
                    "the exported takes",
        default=8, min=0, max=250,
    )

    report_lines: CollectionProperty(type=GC_AIO_ReportLine)
    report_title: StringProperty()
    report_summary: StringProperty()
    report_status: StringProperty()
    report_output: StringProperty()


# -----------------------------------------------------------------------------
# Operators: animation list
# -----------------------------------------------------------------------------

def add_animation_path(settings, filepath):
    """Add a file to the list unless the same file is already listed."""
    full = clean_path(filepath)
    if not full or not has_fbx_extension(full):
        return False
    key = path_key(full)
    if any(path_key(item.filepath) == key for item in settings.animations if item.filepath.strip()):
        return False
    item = settings.animations.add()
    item.filepath = full
    settings.active_animation_index = len(settings.animations) - 1
    return True


class GC_AIO_OT_add_animations(Operator):
    bl_idname = "gcaio.add_animation"
    bl_label = "Add Animation Files"
    bl_description = ("Browse for animation FBX files. Select as many as you like "
                      "(Shift- or Ctrl-click) and confirm")
    bl_options = {'REGISTER', 'INTERNAL'}

    directory: StringProperty(subtype='DIR_PATH', options={'HIDDEN', 'SKIP_SAVE'})
    files: CollectionProperty(type=OperatorFileListElement, options={'HIDDEN', 'SKIP_SAVE'})
    filepath: StringProperty(subtype='FILE_PATH', options={'HIDDEN', 'SKIP_SAVE'})
    filter_glob: StringProperty(default="*.fbx", options={'HIDDEN'})

    def execute(self, context):
        settings = get_settings(context)
        names = [entry.name for entry in self.files if entry.name]
        paths = [os.path.join(self.directory, name) for name in names]
        if not paths and self.filepath:
            paths = [self.filepath]
        paths = [path for path in paths if has_fbx_extension(path)]
        added = sum(add_animation_path(settings, path) for path in paths)
        already = len(paths) - added
        if not paths:
            self.report({'WARNING'}, "No .fbx file was selected.")
        elif already:
            self.report({'INFO'}, f"Added {added} file(s); {already} already in the list.")
        else:
            self.report({'INFO'}, f"Added {added} file(s).")
        return {'FINISHED'}

    def invoke(self, context, _event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


class GC_AIO_OT_add_folder(Operator):
    bl_idname = "gcaio.add_folder"
    bl_label = "Add This Folder"
    bl_description = ("Choose a folder and add every .fbx file in it (not its sub-folders). "
                      "The character FBX is left out")
    bl_options = {'REGISTER', 'INTERNAL'}

    directory: StringProperty(subtype='DIR_PATH', options={'HIDDEN', 'SKIP_SAVE'})
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})
    filter_glob: StringProperty(default="*.fbx", options={'HIDDEN'})

    def execute(self, context):
        settings = get_settings(context)
        folder = clean_path(self.directory)
        if not os.path.isdir(folder):
            self.report({'ERROR'}, "Choose a folder.")
            return {'CANCELLED'}
        base_key = path_key(settings.tpose_fbx)
        added = found = 0
        for name in sorted(os.listdir(folder), key=str.casefold):
            full = os.path.join(folder, name)
            if not has_fbx_extension(name) or not os.path.isfile(full) or path_key(full) == base_key:
                continue
            found += 1
            added += add_animation_path(settings, full)
        if not found:
            self.report({'WARNING'}, "No .fbx files were found in that folder.")
        else:
            self.report({'INFO'}, f"Added {added} file(s); {found - added} already in the list.")
        return {'FINISHED'}

    def invoke(self, context, _event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


class GC_AIO_OT_add_manual_row(Operator):
    bl_idname = "gcaio.add_empty_slot"
    bl_label = "Add Empty Row (Type a Path)"
    bl_description = "Add an empty row, then type or paste a file path into the field below the list"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        settings = get_settings(context)
        settings.animations.add()
        settings.active_animation_index = len(settings.animations) - 1
        return {'FINISHED'}


class GC_AIO_OT_remove_animation(Operator):
    bl_idname = "gcaio.remove_animation"
    bl_label = "Remove Selected Animation"
    bl_description = "Remove the selected row from the list. The file itself is not deleted"
    bl_options = {'REGISTER', 'INTERNAL'}

    @classmethod
    def poll(cls, context):
        settings = get_settings(context)
        return 0 <= settings.active_animation_index < len(settings.animations)

    def execute(self, context):
        settings = get_settings(context)
        index = settings.active_animation_index
        settings.animations.remove(index)
        settings.active_animation_index = max(0, min(index, len(settings.animations) - 1))
        return {'FINISHED'}


class GC_AIO_OT_remove_missing(Operator):
    bl_idname = "gcaio.remove_missing"
    bl_label = "Remove Missing and Empty Rows"
    bl_description = "Remove rows whose file no longer exists and rows without a path"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        settings = get_settings(context)
        removed = 0
        for index in reversed(range(len(settings.animations))):
            path = clean_path(settings.animations[index].filepath)
            if not path or not os.path.isfile(path):
                settings.animations.remove(index)
                removed += 1
        settings.active_animation_index = max(
            0, min(settings.active_animation_index, len(settings.animations) - 1))
        self.report({'INFO'}, f"Removed {removed} row(s).")
        return {'FINISHED'}


class GC_AIO_OT_clear_animations(Operator):
    bl_idname = "gcaio.clear_animations"
    bl_label = "Clear Animation List"
    bl_description = "Remove every row from the list. The files themselves are not deleted"
    bl_options = {'REGISTER', 'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return len(get_settings(context).animations) > 0

    def execute(self, context):
        settings = get_settings(context)
        settings.animations.clear()
        settings.active_animation_index = 0
        return {'FINISHED'}


# -----------------------------------------------------------------------------
# Operators: validate, merge, report
# -----------------------------------------------------------------------------

class GC_AIO_OT_validate(Operator):
    bl_idname = "gcaio.validate"
    bl_label = "Check Files"
    bl_description = ("Check the character, the animation files and the output path without "
                      "importing or exporting anything")
    bl_options = {'REGISTER'}

    def execute(self, context):
        settings = get_settings(context)
        report = Report("File check")
        job = preflight(settings, report, check_output=True, overwrite=True)
        usable = len(job.clips) if job else 0
        if job is None:
            report.status = "FAILED"
            report.summary = "Problems were found. Nothing can be exported yet."
        else:
            for clip in job.clips:
                take = clip["info"].keyed_takes[0]
                report.info(f"{os.path.basename(clip['path'])}: {format_seconds(take.duration)} "
                            f"at {clip['info'].fps:g} FPS, take '{take_name_from_path(clip['path'])}'.")
            if os.path.exists(job.output_path):
                report.warn("The output file already exists. You will be asked before it is replaced.")
            report.status = "WARNING" if report.warning_count else "OK"
            report.summary = (f"{usable} animation file(s) ready, {len(report.skipped)} would be skipped. "
                              "Rig compatibility is checked during the merge.")
        store_report(settings, report)
        redraw_ui(context)
        level = {'OK': 'INFO', 'WARNING': 'WARNING', 'FAILED': 'ERROR'}[report.status]
        self.report({level}, report.summary)
        return {'FINISHED'}


class GC_AIO_OT_merge_export(Operator):
    bl_idname = "gcaio.merge_export"
    bl_label = "Merge and Export FBX"
    bl_description = ("Merge the character with the listed animation files and save one FBX with "
                      "one named take per file. Your current scene is not changed")
    bl_options = {'REGISTER'}

    overwrite: BoolProperty(
        name="Overwrite",
        description="Replace the output file if it already exists",
        default=False,
        options={'SKIP_SAVE'},
    )

    def invoke(self, context, event):
        output = clean_path(get_settings(context).output_fbx)
        if output and os.path.isfile(output) and not self.overwrite:
            self.overwrite = True
            return context.window_manager.invoke_confirm(
                self, event,
                title="Replace the existing file?",
                message=f"{os.path.basename(output)} already exists and will be replaced.",
                confirm_text="Replace",
                icon='WARNING',
            )
        return self.execute(context)

    def execute(self, context):
        settings = get_settings(context)
        report = Report("Merge and export")
        succeeded = False
        try:
            succeeded = run_merge(context, settings, report, overwrite=self.overwrite)
        except MergeAbort as exc:
            report.error(str(exc))
        except Exception as exc:
            report.error(f"Unexpected error: {exc}")
            print(traceback.format_exc())
        finish_report(report, succeeded)
        store_report(get_settings(context), report)
        redraw_ui(context)
        level = {'OK': 'INFO', 'WARNING': 'WARNING', 'FAILED': 'ERROR'}[report.status]
        self.report({level}, report.summary)
        return {'FINISHED'} if succeeded else {'CANCELLED'}


class GC_AIO_OT_copy_report(Operator):
    bl_idname = "gcaio.copy_report"
    bl_label = "Copy Report"
    bl_description = "Copy the full report of the last check or export to the clipboard"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        settings = get_settings(context)
        rows = [f"{ADDON_LABEL} {ADDON_VERSION} - {STUDIO_NAME} ({STUDIO_URL})",
                f"{settings.report_title}: {settings.report_summary}", ""]
        rows += [f"[{line.level}] {line.text}" for line in settings.report_lines]
        context.window_manager.clipboard = "\n".join(rows)
        self.report({'INFO'}, "Report copied to the clipboard.")
        return {'FINISHED'}


class GC_AIO_OT_back_to_scene(Operator):
    bl_idname = "gcaio.back_to_scene"
    bl_label = "Back to My Scene"
    bl_description = "Leave the review scene and return to the scene you were working in"
    bl_options = {'REGISTER', 'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return context.scene.gcaio_source_scene is not None and context.window is not None

    def execute(self, context):
        context.window.scene = context.scene.gcaio_source_scene
        return {'FINISHED'}


# -----------------------------------------------------------------------------
# UI
# -----------------------------------------------------------------------------

REPORT_ICONS = {"INFO": 'DOT', "OK": 'CHECKMARK', "WARNING": 'ERROR', "ERROR": 'CANCEL'}
STATUS_ICONS = {"OK": 'CHECKMARK', "WARNING": 'ERROR', "FAILED": 'CANCEL'}
MAX_PANEL_REPORT_LINES = 14


def wrapped_lines(context, text):
    """Split a message so it fits the sidebar instead of being cut off."""
    region = getattr(context, "region", None)
    width = region.width if region else 320
    scale = context.preferences.system.ui_scale if context.preferences else 1.0
    if scale <= 0.0:  # No interface, for example in background mode.
        scale = 1.0
    characters = max(24, int((width - 75) / (7.0 * scale)))
    return textwrap.wrap(text, characters, break_long_words=True) or [""]


def draw_credit(layout):
    """Studio credit. The website opens only when the artist clicks the button."""
    row = layout.row(align=True)
    row.operator("wm.url_open", text=STUDIO_NAME, icon='URL').url = STUDIO_URL
    row.label(text=f"Free add-on  v{ADDON_VERSION}")


class GC_AIO_UL_animations(UIList):
    def draw_item(self, _context, layout, _data, item, _icon, _active_data, _active_propname, _index):
        path = clean_path(item.filepath)
        if not path:
            layout.label(text="(empty row - type a path below)", icon='DOT')
        elif os.path.isfile(path):
            layout.label(text=os.path.basename(path), icon='ANIM_DATA')
        else:
            layout.label(text=os.path.basename(path) + "  (missing)", icon='ERROR')


class GC_AIO_MT_list_menu(Menu):
    bl_idname = "GC_AIO_MT_list_menu"
    bl_label = "More List Tools"

    def draw(self, _context):
        layout = self.layout
        layout.operator("gcaio.add_empty_slot", icon='GREASEPENCIL')
        layout.operator("gcaio.remove_missing", icon='GHOST_DISABLED')
        layout.separator()
        layout.operator("gcaio.clear_animations", icon='TRASH')


class GC_AIO_PT_main_panel(Panel):
    bl_label = ADDON_LABEL
    bl_idname = "GC_AIO_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = SIDEBAR_TAB

    def draw(self, context):
        layout = self.layout
        settings = get_settings(context)

        draw_credit(layout)
        if context.scene.gcaio_source_scene is not None:
            box = layout.box()
            box.label(text="You are viewing the merged result.", icon='INFO')
            box.operator("gcaio.back_to_scene", icon='LOOP_BACK')

        box = layout.box()
        box.label(text="1. Character", icon='ARMATURE_DATA')
        box.prop(settings, "tpose_fbx", text="")

        box = layout.box()
        count = sum(1 for item in settings.animations if item.filepath.strip())
        box.label(text=f"2. Animations ({count})", icon='ACTION')
        row = box.row()
        row.template_list("GC_AIO_UL_animations", "", settings, "animations",
                          settings, "active_animation_index", rows=5)
        column = row.column(align=True)
        column.operator("gcaio.add_animation", text="", icon='ADD')
        column.operator("gcaio.add_folder", text="", icon='FILE_FOLDER')
        column.operator("gcaio.remove_animation", text="", icon='REMOVE')
        column.separator()
        column.menu("GC_AIO_MT_list_menu", text="", icon='DOWNARROW_HLT')
        if 0 <= settings.active_animation_index < len(settings.animations):
            box.prop(settings.animations[settings.active_animation_index], "filepath", text="")
        if not count:
            box.label(text="Press + and select one or more FBX files.", icon='INFO')

        box = layout.box()
        box.label(text="3. Output", icon='EXPORT')
        box.prop(settings, "output_fbx", text="")

        column = layout.column(align=True)
        column.operator("gcaio.validate", icon='VIEWZOOM')
        row = column.row(align=True)
        row.scale_y = 1.6
        row.operator("gcaio.merge_export", icon='PLAY')


class GC_AIO_PT_advanced(Panel):
    bl_label = "Advanced Settings"
    bl_idname = "GC_AIO_PT_advanced"
    bl_parent_id = "GC_AIO_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = SIDEBAR_TAB
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        settings = get_settings(context)
        column = layout.column()
        column.prop(settings, "strict_rig_check")
        column.label(text="Clips with a different frame rate:")
        column.prop(settings, "fps_policy", text="")
        column.prop(settings, "key_all_bones")
        column.prop(settings, "add_leaf_bones")
        column.separator()
        column.prop(settings, "keep_result_scene")
        sub = column.column()
        sub.active = settings.keep_result_scene
        sub.prop(settings, "nla_gap_frames")
        column.separator()
        column.label(text="One take per NLA strip; no other export mode.", icon='INFO')


class GC_AIO_PT_results(Panel):
    bl_label = "Results"
    bl_idname = "GC_AIO_PT_results"
    bl_parent_id = "GC_AIO_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = SIDEBAR_TAB

    def draw(self, context):
        layout = self.layout
        settings = get_settings(context)
        if not settings.report_status:
            layout.label(text="Nothing has been run yet.", icon='INFO')
            return
        box = layout.box()
        box.alert = settings.report_status == "FAILED"
        box.label(text=settings.report_title, icon=STATUS_ICONS.get(settings.report_status, 'INFO'))
        for part in wrapped_lines(context, settings.report_summary):
            box.label(text=part)
        column = layout.column(align=True)
        lines = settings.report_lines
        # Problems first, so they are visible without scrolling.
        ordered = ([line for line in lines if line.level in ("ERROR", "WARNING")]
                   + [line for line in lines if line.level not in ("ERROR", "WARNING")])
        for line in ordered[:MAX_PANEL_REPORT_LINES]:
            parts = wrapped_lines(context, line.text)
            column.label(text=parts[0], icon=REPORT_ICONS.get(line.level, 'DOT'))
            for part in parts[1:]:
                column.label(text=part, icon='BLANK1')
        if len(ordered) > MAX_PANEL_REPORT_LINES:
            column.label(text=f"... {len(ordered) - MAX_PANEL_REPORT_LINES} more line(s). "
                              "Copy the report to read everything.")
        row = layout.row(align=True)
        row.operator("gcaio.copy_report", icon='COPYDOWN')
        if settings.report_output and os.path.isfile(settings.report_output):
            row.operator("wm.path_open", text="Open Folder", icon='FILE_FOLDER').filepath = \
                os.path.dirname(settings.report_output)


class GC_AIO_Preferences(AddonPreferences):
    bl_idname = __package__ or __name__

    def draw(self, _context):
        layout = self.layout
        draw_credit(layout)
        layout.label(text=f"Open the 3D Viewport sidebar (N) and choose the '{SIDEBAR_TAB}' tab.",
                     icon='INFO')


# -----------------------------------------------------------------------------
# Registration
# -----------------------------------------------------------------------------

CLASSES = (
    GC_AIO_AnimationItem,
    GC_AIO_ReportLine,
    GC_AIO_Settings,
    GC_AIO_OT_add_animations,
    GC_AIO_OT_add_folder,
    GC_AIO_OT_add_manual_row,
    GC_AIO_OT_remove_animation,
    GC_AIO_OT_remove_missing,
    GC_AIO_OT_clear_animations,
    GC_AIO_OT_validate,
    GC_AIO_OT_merge_export,
    GC_AIO_OT_copy_report,
    GC_AIO_OT_back_to_scene,
    GC_AIO_UL_animations,
    GC_AIO_MT_list_menu,
    GC_AIO_PT_main_panel,
    GC_AIO_PT_advanced,
    GC_AIO_PT_results,
    GC_AIO_Preferences,
)


def register():
    if hasattr(bpy.types, "GC_AIO_PT_main_panel"):
        raise RuntimeError(
            f"Another copy of {ADDON_LABEL} is already enabled. Disable and remove the older "
            "version in Preferences > Add-ons, restart Blender, then enable this one.")
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.gcaio_settings = PointerProperty(type=GC_AIO_Settings)
    bpy.types.Scene.gcaio_source_scene = PointerProperty(
        type=bpy.types.Scene,
        name="Source Scene",
        description="The scene this review scene was created from",
    )


def unregister():
    for name in ("gcaio_source_scene", "gcaio_settings"):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)
    for cls in reversed(CLASSES):
        if getattr(cls, "is_registered", False):
            bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()

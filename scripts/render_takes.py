# SPDX-License-Identifier: GPL-3.0-or-later
r"""Render every take of a merged FBX as a sequence of pictures, for the animated
pictures in the documentation (assembled by scripts/make_gifs.py).

The merged file is imported into an empty scene exactly as the add-on wrote it.
Each take is played on the character and rendered with Cycles, with its materials
and textures. The camera follows the character, so takes that travel (walking,
running) stay in the picture.

    blender -b --factory-startup --python scripts/render_takes.py -- <merged.fbx> <output folder>

Writes <output folder>\<take name>\0000.png and so on, with a transparent
background and the character's shadow: every second frame of the
take, at most the first 120 frames (four seconds at 30 FPS).
"""
import bpy, os, sys
from math import radians, sin, cos
from mathutils import Vector

FBX, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
WIDTH, HEIGHT = 480, 640
STEP, MAX_FRAMES = 2, 120
ONLY = sys.argv[sys.argv.index("--") + 3:]  # optional: take names to render

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
scene = bpy.context.scene
armature = next(o for o in scene.objects if o.type == 'ARMATURE')
hips = next(b for b in armature.pose.bones if b.name.endswith("Hips"))

# Cycles, because its shadow catcher shows the character's shadow on a
# transparent background. The GPU is used when Blender has one set up.
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
try:
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            preferences.compute_device_type = kind
            preferences.get_devices()
            if any(d.type == kind for d in preferences.devices):
                for d in preferences.devices:
                    d.use = d.type == kind
                scene.cycles.device = 'GPU'
                break
        except TypeError:
            continue
except Exception:
    pass
scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
scene.render.resolution_percentage = 100
scene.render.film_transparent = True  # the backdrop is added by make_gifs.py
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'

# Light: a dim grey world, a key light with soft shadows and a rim light.
world = bpy.data.worlds.new("Docs")
scene.world = world
world.use_nodes = True
background = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
background.inputs["Color"].default_value = (0.045, 0.05, 0.06, 1.0)
background.inputs["Strength"].default_value = 1.0

def light(name, kind, energy, rotation, size):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    if kind == 'SUN':
        data.angle = radians(size)
    else:
        data.size = size
    obj = bpy.data.objects.new(name, data)
    obj.rotation_euler = [radians(v) for v in rotation]
    scene.collection.objects.link(obj)
    return obj

# The key light comes from the camera side, so the shadow falls behind the
# character and stays inside the picture; the rim light casts no shadow.
light("Key", 'SUN', 3.5, (38, 0, 20), 6)
rim = light("Rim", 'SUN', 2.0, (60, 0, 205), 4)
for attribute in ("use_shadow",):
    if hasattr(rim.data, attribute):
        setattr(rim.data, attribute, False)
if hasattr(rim.data, "cycles"):
    try:
        rim.data.cycles.cast_shadow = False
    except AttributeError:
        pass

# A floor that catches the shadow.
bpy.ops.mesh.primitive_plane_add(size=60)
floor = bpy.context.active_object
material = bpy.data.materials.new("Floor")
material.use_nodes = True
shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
shader.inputs["Base Color"].default_value = (0.09, 0.1, 0.115, 1.0)
shader.inputs["Roughness"].default_value = 0.9
floor.data.materials.append(material)
floor.is_shadow_catcher = True  # only the shadow shows

# Camera aimed at an empty that follows the character.
target = bpy.data.objects.new("Target", None)
scene.collection.objects.link(target)
camera_data = bpy.data.cameras.new("Camera")
camera_data.lens = 50
camera = bpy.data.objects.new("Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
constraint = camera.constraints.new('TRACK_TO')
constraint.target = target
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'
DISTANCE, AZIMUTH, HEIGHT_ABOVE = 4.3, radians(28), 0.35

def hips_position(frame):
    scene.frame_set(frame)
    return armature.matrix_world @ hips.head

def take_name(action):
    return action.name.split("|")[-1]

actions = list(bpy.data.actions)  # the importer makes one Action per take
armature.animation_data_create()
for action in sorted(actions, key=take_name):
    name = take_name(action)
    if ONLY and name not in ONLY:
        continue
    armature.animation_data.action = action
    if hasattr(armature.animation_data, "action_slot") and action.slots:
        armature.animation_data.action_slot = action.slots[0]
    first, last = (int(round(v)) for v in action.frame_range)
    last = min(last, first + MAX_FRAMES - 1)
    start, end = hips_position(first), hips_position(last)
    folder = os.path.join(OUT, name)
    os.makedirs(folder, exist_ok=True)
    for index, frame in enumerate(range(first, last + 1, STEP)):
        t = (frame - first) / max(1, last - first)
        follow = start.lerp(end, t)
        follow.z = 1.05
        target.location = follow
        camera.location = follow + Vector((DISTANCE * sin(AZIMUTH), -DISTANCE * cos(AZIMUTH), HEIGHT_ABOVE))
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(folder, "%04d.png" % index)
        bpy.ops.render.render(write_still=True)
    print("RENDERED", name, first, last)

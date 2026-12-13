# SPDX-License-Identifier: GPL-3.0-or-later
r"""Capture the documentation screenshots from a real Blender window.

Nothing is drawn or faked: Blender is started with a window, the built add-on is
installed through the Preferences file browser, and the panel is driven with
operators and simulated mouse input (Blender's --enable-event-simulate option).
Each image is a ``screen.screenshot`` of the Blender window.

Preparation (so that no personal path shows up in the images):

1. Build the packages:            python scripts/build.py --blender <blender>
2. Make a folder on a neutral path, for example a drive mapped with
   ``subst Q: <some empty folder>``, laid out like this:

       Q:\Downloads\game_character_all_in_one.py     (from dist/)
       Q:\Mixamo\David_Tpose.fbx                     (a Mixamo character, FBX Binary, T-pose)
       Q:\Mixamo\Animations\*.fbx                    (ten Mixamo clips, Without Skin)
       Q:\Mixamo\Problem_Files\                      (files that must be skipped, see below)
       Q:\Mixamo\Merged\                             (empty; the output goes here)

   Mixamo files may not be redistributed, so they are not in the repository.
   Problem_Files holds: "Breathing Idle.fbx" (a good clip), "Skeleton without
   animation.fbx" (a clip's skeleton exported without keys), "Jump and
   Punching.fbx" (two clips as two takes), "Waving (other skeleton).fbx" (one
   bone renamed), "Walking (text format).fbx" (exported as ASCII FBX from 3ds
   Max). "Running (moved away).fbx" must not exist.

3. Use a fresh, empty Blender profile so the interface is the default one, with
   the add-on installed and the splash screen off:

       set BLENDER_USER_RESOURCES=Q:\BlenderUser
       blender -b --factory-startup --python-expr "import bpy; bpy.context.preferences.view.show_splash = False; bpy.ops.wm.save_userpref()"

4. Run, with the same BLENDER_USER_RESOURCES:

       blender --enable-event-simulate -p 40 40 1700 1150 --python scripts/capture_screenshots.py -- <output folder> <root, e.g. Q:\> tutorial

   Phase ``install`` (images 01 to 03) needs a profile without the add-on and a
   1600 x 950 window; its mouse positions assume that size and scale 1.0.
   Phase ``tutorial`` makes the other Blender images and the frames of the
   animated workflow picture (see scripts/make_gifs.py). Look at every image
   before committing it.
"""
import bpy, os, sys
OUT = sys.argv[sys.argv.index("--") + 1]
ROOT = sys.argv[sys.argv.index("--") + 2]
PHASES = sys.argv[sys.argv.index("--") + 3:]
DOWNLOADS = os.path.join(ROOT, "Downloads", "")
DEMO = os.path.join(ROOT, "Demo")
ANIMATIONS = os.path.join(DEMO, "Animations", "")
wm = bpy.context.window_manager
main = wm.windows[0]
MODULE = "game_character_all_in_one"
TAB = "All in One FBX Character"

def region_of(area, kind='WINDOW'):
    return next(r for r in area.regions if r.type == kind)

def ctx(window, area, kind='WINDOW'):
    return bpy.context.temp_override(window=window, area=area, region=region_of(area, kind))

def find_area(kind, window=None):
    for w in ([window] if window else wm.windows):
        for a in w.screen.areas:
            if a.type == kind:
                return w, a
    return None, None

def shot(name, window=None):
    window = window or main
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    with bpy.context.temp_override(window=window, area=area):
        bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name))
    print("SHOT", name, window.width, window.height)

def area_rect(area, kind=None):
    """(x0, y0, x1, y1) of an area, or of one of its regions, in window pixels from the bottom left."""
    if kind:
        r = region_of(area, kind)
        return (r.x, r.y, r.x + r.width, r.y + r.height)
    return (area.x, area.y, area.x + area.width, area.y + area.height)

def panel_rect():
    """The sidebar of the main 3D Viewport, where the add-on's panel is."""
    w, a = find_area('VIEW_3D', main)
    return area_rect(a, 'UI')

def union(*rects):
    return (min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects))

def crop(name, rect, window=None, margin=4):
    """Screenshot of the window, cut down to one rectangle so the image shows only what the step is about."""
    import numpy
    window = window or main
    temp = "_full_" + os.path.basename(name)
    full = os.path.join(OUT, temp)
    shot(temp, window)
    image = bpy.data.images.load(full)
    w, h = image.size
    pixels = numpy.empty(w * h * 4, dtype=numpy.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(h, w, 4)
    x0, y0, x1, y1 = rect
    x0, y0 = max(0, x0 - margin), max(0, y0 - margin)
    x1, y1 = min(w, x1 + margin), min(h, y1 + margin)
    part = numpy.ascontiguousarray(pixels[y0:y1, x0:x1, :])
    out = bpy.data.images.new("crop", x1 - x0, y1 - y0, alpha=True)
    out.pixels.foreach_set(part.ravel())
    out.filepath_raw = os.path.join(OUT, name)
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(image); bpy.data.images.remove(out)
    os.remove(full)
    print("CROP", name, x1 - x0, y1 - y0)

def mouse(window, x, y, kind='MOUSEMOVE', value='NOTHING'):
    window.event_simulate(type=kind, value=value, x=int(x), y=int(y))

def others():
    return [w for w in wm.windows if w != main]

def settings():
    return bpy.data.scenes["Scene"].gcaio_settings

from math import radians
from mathutils import Euler, Vector

def set_view(area, target, distance, euler_deg, shift=0.0):
    rv3d = area.spaces.active.region_3d
    rotation = Euler([radians(v) for v in euler_deg]).to_quaternion()
    rv3d.view_perspective = 'PERSP'
    rv3d.view_rotation = rotation
    rv3d.view_distance = distance
    rv3d.view_location = Vector(target) + rotation @ Vector((shift, 0.0, 0.0))

def save_view(area):
    rv3d = area.spaces.active.region_3d
    return (rv3d.view_location.copy(), rv3d.view_distance, rv3d.view_rotation.copy())

def restore_view(area, saved):
    rv3d = area.spaces.active.region_3d
    rv3d.view_location, rv3d.view_distance, rv3d.view_rotation = saved

steps = []
state = {}
def step(delay=0.6):
    def deco(fn):
        steps.append((fn, delay))
        return fn
    return deco

# ---------------------------------------------------------------- install
if "install" in PHASES:
    @step(1.5)
    def open_prefs():
        with bpy.context.temp_override(window=main):
            bpy.ops.screen.userpref_show(section='ADDONS')

    @step(0.8)
    def prefs_menu():
        w = others()[0]
        mouse(w, 640, 330)

    @step(1.0)
    def prefs_menu2():
        w = others()[0]
        a = w.screen.areas[0]
        with ctx(w, a):
            bpy.ops.wm.call_menu(name="USERPREF_MT_addons_settings")

    @step(0.35)
    def prefs_menu3():
        mouse(others()[0], 600, 300)

    @step(0.8)
    def prefs_shot():
        shot("01_preferences_install_from_disk.png", others()[0])
        w = others()[0]
        mouse(w, 300, 200)
        w.event_simulate(type='ESC', value='PRESS')

    @step(0.5)
    def prefs_esc():
        others()[0].event_simulate(type='ESC', value='RELEASE')

    @step(1.5)
    def install_browser():
        w = others()[0]
        with ctx(w, w.screen.areas[0]):
            bpy.ops.preferences.addon_install('INVOKE_DEFAULT')

    @step(1.0)
    def install_browser_setup():
        w, a = find_area('FILE_BROWSER')
        space = a.spaces.active
        space.show_region_toolbar = False
        params = space.params
        params.directory = DOWNLOADS.encode()
        params.filename = "game_character_all_in_one.py"
        print("FB window", w.width, w.height)

    @step(1.0)
    def install_browser_shot():
        w, a = find_area('FILE_BROWSER')
        with ctx(w, a):
            try:
                bpy.ops.file.select_all(action='DESELECT')
            except Exception as e:
                print("select fail", e)
        a.spaces.active.params.filename = "game_character_all_in_one.py"

    @step(1.0)
    def install_browser_shot2():
        w, a = find_area('FILE_BROWSER')
        shot("02_select_addon_file.png", w)

    @step(1.5)
    def install_execute():
        w, a = find_area('FILE_BROWSER')
        with ctx(w, a):
            bpy.ops.file.execute()

    @step(1.0)
    def enable_addon():
        print("WINDOWS", [(w.width, w.height, [a.type for a in w.screen.areas]) for w in wm.windows])
        bpy.ops.preferences.addon_enable(module=MODULE)
        w, a = find_area('PREFERENCES')
        if w is None:
            with bpy.context.temp_override(window=main):
                bpy.ops.screen.userpref_show(section='ADDONS')

    @step(1.0)
    def expand_addon():
        w, a = find_area('PREFERENCES')
        wm.addon_search = "Game Character"
        try:
            with ctx(w, a):
                bpy.ops.preferences.addon_expand(module=MODULE)
        except Exception as e:
            print("expand fail", e)
        a.tag_redraw()

    @step(0.8)
    def prefs_enabled_shot():
        w, a = find_area('PREFERENCES')
        shot("03_addon_enabled_tiho_studio.png", w)

    @step(1.0)
    def close_prefs():
        w, a = find_area('PREFERENCES')
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()
        bpy.ops.wm.save_userpref()

# ---------------------------------------------------------------- tutorial
# Every Blender image of the tutorials, made with a real Mixamo character and ten
# real Mixamo clips (see the layout in the docstring). Images are cropped to the
# part of the window each step is about. Frames for the animated workflow picture
# are saved in <output>\workflow\.
MIXAMO = os.path.join(ROOT, "Mixamo")
ANIMS = os.path.join(MIXAMO, "Animations", "")
PROBLEMS = os.path.join(MIXAMO, "Problem_Files")
PROBLEM_FILES = ("Breathing Idle", "Skeleton without animation", "Jump and Punching",
                 "Waving (other skeleton)", "Walking (text format)", "Running (moved away)")
if "tutorial" in PHASES:
    os.makedirs(os.path.join(OUT, "workflow"), exist_ok=True)

    def view3d():
        return find_area('VIEW_3D', main)[1]

    def frame(name):
        """One frame of the animated workflow picture: the 3D Viewport with the sidebar."""
        crop(os.path.join("workflow", name), area_rect(view3d()))

    def browser_frame(name):
        w, a = find_area('FILE_BROWSER')
        shot(os.path.join("workflow", name), w)

    def show_character(scene):
        a = view3d()
        space = a.spaces.active
        space.overlay.show_bones = False
        space.shading.type = 'MATERIAL'
        for o in scene.objects:
            o.select_set(False)

    def strip(name):
        scene = main.scene
        arm = next(o for o in scene.objects if o.type == 'ARMATURE')
        return arm.animation_data.nla_tracks[0].strips[name]

    @step(0.8)
    def t_start():
        # Larger interface text, so the cropped images read well in the docs.
        bpy.context.preferences.view.ui_scale = 1.15
        # Start from an empty scene instead of the default cube.
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        a = view3d()
        a.spaces.active.show_region_ui = True
        state["view"] = save_view(a)

    @step(0.8)
    def t_tab():
        r = region_of(view3d(), 'UI')
        r.active_panel_category = TAB
        mouse(main, r.x + 1, r.y + r.height // 2)

    @step(0.4)
    def t_drag1():
        r = region_of(view3d(), 'UI')
        state["edge"] = (r.x + 1, r.y + r.height // 2)
        mouse(main, *state["edge"], kind='LEFTMOUSE', value='PRESS')

    @step(0.4)
    def t_drag2():
        x, y = state["edge"]
        mouse(main, x - 100, y)

    @step(0.4)
    def t_drag3():
        x, y = state["edge"]
        mouse(main, x - 200, y)

    @step(0.8)
    def t_drag4():
        x, y = state["edge"]
        mouse(main, x - 200, y, kind='LEFTMOUSE', value='RELEASE')

    @step(0.8)
    def t_empty_shot():
        mouse(main, 300, 300)
        crop("04_sidebar_panel.png", panel_rect())
        frame("01_empty.png")

    @step(1.5)
    def t_add_browser():
        with ctx(main, view3d()):
            bpy.ops.gcaio.add_animation('INVOKE_DEFAULT')

    @step(1.0)
    def t_add_setup():
        w, a = find_area('FILE_BROWSER')
        space = a.spaces.active
        space.show_region_toolbar = False
        space.params.directory = ANIMS.encode()

    @step(1.0)
    def t_add_select():
        w, a = find_area('FILE_BROWSER')
        with ctx(w, a):
            bpy.ops.file.select_all(action='SELECT')

    @step(1.0)
    def t_add_shot():
        w, a = find_area('FILE_BROWSER')
        shot("06_select_animation_files.png", w)
        browser_frame("02_browser.png")

    @step(1.2)
    def t_add_execute():
        w, a = find_area('FILE_BROWSER')
        with ctx(w, a):
            bpy.ops.file.execute()

    @step(1.0)
    def t_fill():
        s = settings()
        s.tpose_fbx = os.path.join(MIXAMO, "David_Tpose.fbx")
        print("SUGGESTED", s.output_fbx)
        s.output_fbx = os.path.join(MIXAMO, "Merged", "David_All_Animations.fbx")
        s.active_animation_index = 0
        mouse(main, 300, 300)

    @step(1.0)
    def t_filled_shot():
        crop("08_panel_ready.png", panel_rect())
        frame("03_ready.png")

    @step(1.5)
    def t_folder_browser():
        with ctx(main, view3d()):
            bpy.ops.gcaio.add_folder('INVOKE_DEFAULT')

    @step(1.0)
    def t_folder_setup():
        w, a = find_area('FILE_BROWSER')
        space = a.spaces.active
        space.show_region_toolbar = False
        space.params.directory = ANIMS.encode()

    @step(1.0)
    def t_folder_shot():
        w, a = find_area('FILE_BROWSER')
        shot("07_add_folder.png", w)
        with ctx(w, a):
            bpy.ops.file.cancel()

    @step(1.5)
    def t_validate():
        with ctx(main, view3d()):
            bpy.ops.gcaio.validate()

    @step(1.0)
    def t_validate_shot():
        crop("09_check_files.png", panel_rect())
        frame("04_checked.png")

    @step(6.0)
    def t_export():
        with ctx(main, view3d()):
            print("EXPORT", bpy.ops.gcaio.merge_export('INVOKE_DEFAULT'))

    @step(1.5)
    def t_frame():
        scene = main.scene
        print("SCENE NOW", scene.name)
        kick = strip("Mma Kick")
        scene.frame_set(int(kick.frame_start + 0.45 * (kick.frame_end - kick.frame_start)))
        show_character(scene)
        set_view(view3d(), (0.0, 0.0, 0.9), 3.6, (80, 0, 30), shift=0.75)

    @step(6.0)
    def t_result_wait():
        pass  # material preview compiles its shaders

    @step(1.0)
    def t_result_shot():
        crop("10_merged_result.png", area_rect(view3d()))
        frame("05_result.png")
        # Then play part of three takes for the animated picture.
        state["play"] = []
        for name, count in (("Mma Kick", 48), ("Hip Hop Dancing", 60), ("Waving", 16)):
            st = strip(name)
            first = int(st.frame_start)
            state["play"] += [first + i for i in range(0, min(count, int(st.frame_end - st.frame_start)), 2)]
        state["play_i"] = 0
        main.scene.frame_set(state["play"][0])

    for _ in range(70):
        @step(0.25)
        def t_play():
            i = state["play_i"]
            if i >= len(state["play"]):
                return
            crop(os.path.join("workflow", "play_%03d.png" % i), area_rect(view3d()))
            state["play_i"] = i + 1
            if i + 1 < len(state["play"]):
                main.scene.frame_set(state["play"][i + 1])

    @step(1.5)
    def t_nla_workspace():
        main.workspace = bpy.data.workspaces["Animation"]

    @step(1.0)
    def t_nla_setup():
        w, a = find_area('DOPESHEET_EDITOR', main)
        a.ui_type = 'NLA_EDITOR'
        dance = strip("Hip Hop Dancing")
        main.scene.frame_set(int((dance.frame_start + dance.frame_end) / 2))
        for area in main.screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.overlay.show_bones = False
                area.spaces.active.shading.type = 'MATERIAL'

    @step(1.0)
    def t_nla_frame():
        for a in main.screen.areas:
            if a.type == 'NLA_EDITOR':
                with ctx(main, a):
                    bpy.ops.nla.view_all()
            elif a.type == 'VIEW_3D':
                with ctx(main, a):
                    bpy.ops.view3d.view_all()

    @step(5.0)
    def t_nla_wait():
        pass

    @step(1.0)
    def t_nla_shot():
        nla = next(a for a in main.screen.areas if a.type == 'NLA_EDITOR')
        views = [a for a in main.screen.areas if a.type == 'VIEW_3D']
        big = max(views, key=lambda a: a.width * a.height)
        crop("11_review_nla_takes.png", union(area_rect(nla), area_rect(big)))
        main.workspace = bpy.data.workspaces["Layout"]

    @step(6.0)
    def t_problems():
        with ctx(main, view3d()):
            bpy.ops.gcaio.back_to_scene()
        s = settings()
        s.animations.clear()
        for name in PROBLEM_FILES:
            s.animations.add().filepath = os.path.join(PROBLEMS, name + ".fbx")
        s.output_fbx = os.path.join(MIXAMO, "Merged", "Problem_Test.fbx")
        with ctx(main, view3d()):
            print("PROBLEM EXPORT", bpy.ops.gcaio.merge_export('INVOKE_DEFAULT'))

    @step(1.0)
    def t_problems_view():
        show_character(main.scene)
        set_view(view3d(), (0.0, 0.0, 0.9), 3.6, (80, 0, 30), shift=0.75)
        mouse(main, 300, 300)

    @step(1.0)
    def t_problems_shot():
        crop("12_skipped_files_report.png", panel_rect())

    @step(1.0)
    def t_overwrite_prepare():
        with ctx(main, view3d()):
            bpy.ops.gcaio.back_to_scene()
        restore_view(view3d(), state["view"])
        mouse(main, 600, 600)

    @step(1.2)
    def t_overwrite_invoke():
        with ctx(main, view3d()):
            print("OVERWRITE INVOKE", bpy.ops.gcaio.merge_export('INVOKE_DEFAULT'))

    @step(0.8)
    def t_overwrite_shot():
        r = panel_rect()
        crop("13_confirm_overwrite.png", (r[0] - 300, r[3] - 560, r[2], r[3]))
        main.event_simulate(type='ESC', value='PRESS')

    @step(0.8)
    def t_overwrite_esc():
        main.event_simulate(type='ESC', value='RELEASE')

    def advanced_header():
        # Where the Advanced Settings header is drawn at interface scale 1.15 in the
        # 1700 x 1150 window, measured from the top left corner of the sidebar.
        r = panel_rect()
        return r[0] + 96, r[3] - 504

    @step(0.5)
    def t_advanced_move():
        mouse(main, *advanced_header())

    @step(0.3)
    def t_advanced_press():
        mouse(main, *advanced_header(), kind='LEFTMOUSE', value='PRESS')

    @step(1.0)
    def t_advanced_release():
        mouse(main, *advanced_header(), kind='LEFTMOUSE', value='RELEASE')

    @step(0.8)
    def t_advanced_away():
        mouse(main, 300, 300)

    @step(1.0)
    def t_advanced_shot():
        crop("14_advanced_settings.png", panel_rect())

@step(0)
def quit_blender():
    bpy.ops.wm.quit_blender()

state["i"] = 0
def tick():
    i = state["i"]
    if i >= len(steps):
        return None
    fn, delay = steps[i]
    state["i"] += 1
    print("STEP", fn.__name__)
    try:
        fn()
    except Exception:
        import traceback; traceback.print_exc()
        sys.stdout.flush()
        bpy.ops.wm.quit_blender()
        return None
    sys.stdout.flush()
    return max(delay, 0.01)

bpy.app.timers.register(tick, first_interval=2.0)

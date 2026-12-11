# SPDX-License-Identifier: GPL-3.0-or-later
r"""Capture the documentation screenshots from a real Blender window.

Nothing is drawn or faked: Blender is started with a window, the built add-on is
installed through the Preferences file browser, and the panel is driven with
operators and simulated mouse input (Blender's --enable-event-simulate option).
Each image is a ``screen.screenshot`` of the Blender window.

Preparation (so that no personal path shows up in the images):

1. Build the packages:            python scripts/build.py --blender <blender>
2. Generate the fixtures:         blender -b --factory-startup --python tests/fixtures.py
3. Make a demo folder on a neutral path, for example a drive mapped with
   ``subst Q: <some empty folder>``, laid out like this:

       Q:\Downloads\game_character_all_in_one.py     (from dist/)
       Q:\Demo\Character_Tpose.fbx                   (tests/_fixtures/)
       Q:\Demo\Animations\*.fbx                      (tests/_fixtures/clips/)
       Q:\Demo\Problem_Files\Idle.fbx                (clips/Idle.fbx)
       Q:\Demo\Problem_Files\Skeleton_Only.fbx       (bad/NoAnim.fbx)
       Q:\Demo\Problem_Files\Two_Takes.fbx           (bad/TwoTakes.fbx)
       Q:\Demo\Problem_Files\Other_Scale.fbx         (bad/BadScale.fbx)
       Q:\Demo\Problem_Files\Other_Skeleton.fbx      (bad/BadNames.fbx)
       Q:\Demo\Problem_Files\Text_Format.fbx         (bad/Ascii.fbx)
       Q:\Demo\Merged\                               (empty; the output goes here)

4. Use a fresh, empty Blender profile so the interface is the default one, and
   switch the splash screen off in it once:

       set BLENDER_USER_RESOURCES=Q:\BlenderUser
       blender -b --factory-startup --python-expr "import bpy; bpy.context.preferences.view.show_splash = False; bpy.ops.wm.save_userpref()"

5. Run, with the same BLENDER_USER_RESOURCES:

       blender --enable-event-simulate -p 40 40 1600 950 --python scripts/capture_screenshots.py -- <output folder> <demo root, e.g. Q:\> install panel

The mouse positions used for the two real clicks (sidebar edge drag, Advanced
Settings header) assume that 1600 x 950 window and interface scale 1.0. Look at
every image before committing it.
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

# ---------------------------------------------------------------- panel
if "panel" in PHASES:
    @step(0.8)
    def open_sidebar():
        w, a = find_area('VIEW_3D', main)
        a.spaces.active.show_region_ui = True
        state["view"] = save_view(a)

    @step(0.8)
    def pick_tab():
        w, a = find_area('VIEW_3D', main)
        r = region_of(a, 'UI')
        r.active_panel_category = TAB
        print("UI region", r.x, r.y, r.width, r.height)
        mouse(main, r.x + 1, r.y + r.height // 2)

    @step(0.4)
    def drag1():
        w, a = find_area('VIEW_3D', main)
        r = region_of(a, 'UI')
        state["edge"] = (r.x + 1, r.y + r.height // 2)
        mouse(main, *state["edge"], kind='LEFTMOUSE', value='PRESS')

    @step(0.4)
    def drag2():
        x, y = state["edge"]
        mouse(main, x - 90, y)

    @step(0.4)
    def drag3():
        x, y = state["edge"]
        mouse(main, x - 190, y)

    @step(0.8)
    def drag4():
        x, y = state["edge"]
        mouse(main, x - 190, y, kind='LEFTMOUSE', value='RELEASE')

    @step(0.8)
    def panel_empty_shot():
        w, a = find_area('VIEW_3D', main)
        r = region_of(a, 'UI')
        print("UI region after drag", r.x, r.y, r.width, r.height)
        mouse(main, 500, 500)
        shot("04_sidebar_panel.png")

    @step(1.5)
    def add_files_browser():
        w, a = find_area('VIEW_3D', main)
        with ctx(w, a):
            bpy.ops.gcaio.add_animation('INVOKE_DEFAULT')

    @step(1.0)
    def add_files_setup():
        w, a = find_area('FILE_BROWSER')
        space = a.spaces.active
        space.show_region_toolbar = False
        space.params.directory = ANIMATIONS.encode()

    @step(1.0)
    def add_files_select():
        w, a = find_area('FILE_BROWSER')
        with ctx(w, a):
            bpy.ops.file.select_all(action='SELECT')

    @step(1.0)
    def add_files_shot():
        w, a = find_area('FILE_BROWSER')
        shot("05_select_animation_files.png", w)

    @step(1.2)
    def add_files_execute():
        w, a = find_area('FILE_BROWSER')
        with ctx(w, a):
            bpy.ops.file.execute()

    @step(1.0)
    def fill_paths():
        s = settings()
        print("LIST", [i.filepath for i in s.animations])
        s.tpose_fbx = os.path.join(DEMO, "Character_Tpose.fbx")
        print("SUGGESTED", s.output_fbx)
        s.output_fbx = os.path.join(DEMO, "Merged", "Character_All_Animations.fbx")
        s.active_animation_index = 0

    @step(0.8)
    def filled_shot():
        shot("06_inputs_and_output.png")

    @step(1.5)
    def add_folder_browser():
        w, a = find_area('VIEW_3D', main)
        with ctx(w, a):
            bpy.ops.gcaio.add_folder('INVOKE_DEFAULT')

    @step(1.0)
    def add_folder_setup():
        w, a = find_area('FILE_BROWSER')
        space = a.spaces.active
        space.show_region_toolbar = False
        space.params.directory = ANIMATIONS.encode()

    @step(1.0)
    def add_folder_shot():
        w, a = find_area('FILE_BROWSER')
        shot("07_add_folder.png", w)
        with ctx(w, a):
            bpy.ops.file.cancel()

    @step(1.0)
    def validate():
        w, a = find_area('VIEW_3D', main)
        with ctx(w, a):
            bpy.ops.gcaio.validate()

    @step(1.0)
    def validate_shot():
        shot("08_check_files.png")

    @step(2.5)
    def export():
        w, a = find_area('VIEW_3D', main)
        with ctx(w, a):
            print("EXPORT", bpy.ops.gcaio.merge_export('INVOKE_DEFAULT'))

    @step(1.0)
    def frame_result():
        w, a = find_area('VIEW_3D', main)
        print("SCENE NOW", main.scene.name)
        set_view(a, (0.0, 0.0, 0.95), 6.0, (78, 0, 35), shift=1.25)

    @step(1.0)
    def result_shot():
        shot("09_export_result.png")

    @step(1.5)
    def nla_workspace():
        main.workspace = bpy.data.workspaces["Animation"]

    @step(1.0)
    def nla_setup():
        print("AREAS", [(a.type, a.ui_type, a.x, a.y, a.width, a.height) for a in main.screen.areas])
        w, a = find_area('DOPESHEET_EDITOR', main)
        a.ui_type = 'NLA_EDITOR'
        scene = main.scene
        arm = next(o for o in scene.objects if o.type == 'ARMATURE')
        strips = arm.animation_data.nla_tracks[0].strips
        walk = strips["Walk_RootMotion"]
        scene.frame_set(int((walk.frame_start + walk.frame_end) / 2))

    @step(1.0)
    def nla_frame():
        for a in main.screen.areas:
            if a.type == 'NLA_EDITOR':
                with ctx(main, a):
                    bpy.ops.nla.view_all()
            elif a.type == 'VIEW_3D':
                with ctx(main, a):
                    bpy.ops.view3d.view_all()

    @step(1.0)
    def nla_shot():
        shot("10_review_nla_takes.png")
        main.workspace = bpy.data.workspaces["Layout"]

    @step(1.5)
    def problems_setup():
        w, a = find_area('VIEW_3D', main)
        with ctx(w, a):
            bpy.ops.gcaio.back_to_scene()
        s = settings()
        s.animations.clear()
        for name in ("Idle", "Skeleton_Only", "Two_Takes", "Other_Scale", "Other_Skeleton", "Text_Format", "Moved_Away"):
            s.animations.add().filepath = os.path.join(DEMO, "Problem_Files", name + ".fbx")
        s.output_fbx = os.path.join(DEMO, "Merged", "Problem_Test.fbx")
        with ctx(w, a):
            try:
                print("PROBLEM EXPORT", bpy.ops.gcaio.merge_export('INVOKE_DEFAULT'))
            except Exception as e:
                print("problem export exc", e)

    @step(1.0)
    def problems_view():
        w, a = find_area('VIEW_3D', main)
        set_view(a, (0.0, 0.0, 0.95), 6.0, (78, 0, 35), shift=1.25)

    @step(1.0)
    def problems_shot():
        shot("11_skipped_files_report.png")

    @step(1.0)
    def overwrite_prepare():
        w, a = find_area('VIEW_3D', main)
        with ctx(w, a):
            bpy.ops.gcaio.back_to_scene()
        restore_view(a, state["view"])
        mouse(main, 560, 520)

    @step(1.2)
    def overwrite_invoke():
        w, a = find_area('VIEW_3D', main)
        with ctx(w, a):
            print("OVERWRITE INVOKE", bpy.ops.gcaio.merge_export('INVOKE_DEFAULT'))

    @step(0.8)
    def overwrite_shot():
        shot("12_confirm_overwrite.png")
        main.event_simulate(type='ESC', value='PRESS')

    @step(0.8)
    def overwrite_esc():
        main.event_simulate(type='ESC', value='RELEASE')

    @step(0.5)
    def advanced_move():
        mouse(main, 930, 950 - 528)

    @step(0.3)
    def advanced_press():
        mouse(main, 930, 950 - 528, kind='LEFTMOUSE', value='PRESS')

    @step(1.0)
    def advanced_release():
        mouse(main, 930, 950 - 528, kind='LEFTMOUSE', value='RELEASE')

    @step(0.8)
    def advanced_shot():
        mouse(main, 500, 500)
        shot("13_advanced_settings.png")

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

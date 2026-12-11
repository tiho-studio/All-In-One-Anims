# SPDX-License-Identifier: GPL-3.0-or-later
"""Install, enable, disable, re-install and remove the built packages in Blender.

Build first (``python scripts/build.py --blender <blender>``), then run with a
throw-away user folder so your own Blender settings are not touched:

    set BLENDER_USER_RESOURCES=<empty temp folder>
    blender -b --factory-startup --python tests/test_install.py

The script refuses to run unless BLENDER_USER_RESOURCES is set.
"""

import glob
import os
import sys
import webbrowser

import bpy
import addon_utils

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
MODULE = "game_character_all_in_one"
EXTENSION_MODULE = f"bl_ext.user_default.{MODULE}"

BROWSER_CALLS = []
webbrowser.open = lambda *args, **kwargs: BROWSER_CALLS.append(args) or True
RESULTS = []


def check(name, condition, detail=""):
    RESULTS.append((name, bool(condition)))
    print(f"{'PASS' if condition else 'FAIL'}: {name}{' - ' + str(detail) if detail else ''}")


def panel_registered():
    return hasattr(bpy.types, "GC_AIO_PT_main_panel") and hasattr(bpy.types.Scene, "gcaio_settings")


def main():
    if not os.environ.get("BLENDER_USER_RESOURCES"):
        print("Set BLENDER_USER_RESOURCES to an empty temporary folder first.")
        return 2
    standalone = os.path.join(DIST, MODULE + ".py")
    archives = sorted(glob.glob(os.path.join(DIST, MODULE + "-*.zip")))
    if not os.path.isfile(standalone) or not archives:
        print("Build the packages first: python scripts/build.py --blender <blender>")
        return 2

    # --- Standalone .py (Preferences > Add-ons > Install from Disk) ---
    check("nothing registered before install", not panel_registered())
    bpy.ops.preferences.addon_install(filepath=standalone, overwrite=True)
    installed = [module for module in addon_utils.modules(refresh=True) if module.__name__ == MODULE]
    check("standalone .py is listed after install", len(installed) == 1)
    info = addon_utils.module_bl_info(installed[0]) if installed else {}
    check("Preferences metadata: author is tiho.studio", info.get("author") == "tiho.studio", info.get("author"))
    check("Preferences metadata: website is https://tiho.studio/", info.get("doc_url") == "https://tiho.studio/")
    check("Preferences metadata: name", info.get("name") == "Game Character All in One")

    bpy.ops.preferences.addon_enable(module=MODULE)
    check("standalone: enabled", panel_registered() and MODULE in bpy.context.preferences.addons)
    panel = getattr(bpy.types, "GC_AIO_PT_main_panel", None)
    check("sidebar tab is 'All in One FBX Character'",
          panel is not None and panel.bl_category == "All in One FBX Character")
    check("operators are callable", hasattr(bpy.ops.gcaio, "merge_export")
          and bpy.ops.gcaio.validate.poll() and bpy.ops.gcaio.add_empty_slot() == {'FINISHED'})

    bpy.ops.preferences.addon_disable(module=MODULE)
    check("standalone: disabled cleanly", not panel_registered())
    bpy.ops.preferences.addon_enable(module=MODULE)
    check("standalone: enabled again", panel_registered())

    # Re-install over the top (an update), then enable again.
    bpy.ops.preferences.addon_install(filepath=standalone, overwrite=True)
    bpy.ops.preferences.addon_enable(module=MODULE)
    check("standalone: re-installed and enabled", panel_registered())
    copies = [module for module in addon_utils.modules(refresh=True) if module.__name__ == MODULE]
    check("standalone: still exactly one copy", len(copies) == 1)

    try:
        bpy.ops.preferences.addon_remove(module=MODULE)
    except RuntimeError as exc:
        # Without a window Blender's own operator fails on its final UI redraw,
        # after the add-on has been disabled and its file deleted.
        if "tag_redraw" not in str(exc):
            raise
    check("standalone: removed", not panel_registered()
          and not [m for m in addon_utils.modules(refresh=True) if m.__name__ == MODULE])

    # --- Extension ZIP (Preferences > Get Extensions > Install from Disk) ---
    archive = archives[-1]
    bpy.ops.extensions.package_install_files(filepath=archive, repo="user_default", enable_on_install=True)
    check("extension: installed and enabled",
          panel_registered() and EXTENSION_MODULE in bpy.context.preferences.addons)
    bpy.ops.preferences.addon_disable(module=EXTENSION_MODULE)
    check("extension: disabled cleanly", not panel_registered())
    bpy.ops.preferences.addon_enable(module=EXTENSION_MODULE)
    check("extension: enabled again", panel_registered())
    bpy.ops.extensions.package_install_files(filepath=archive, repo="user_default", enable_on_install=True)
    check("extension: re-installed and enabled", panel_registered())
    preferences = bpy.context.preferences.addons[EXTENSION_MODULE].preferences
    check("extension: add-on preferences are available", preferences is not None)
    bpy.ops.preferences.addon_disable(module=EXTENSION_MODULE)
    check("extension: disabled at the end", not panel_registered())

    check("no browser was opened by installing or enabling", BROWSER_CALLS == [])

    failed = [name for name, passed in RESULTS if not passed]
    print(f"\nBLENDER {bpy.app.version_string} | install checks: {len(RESULTS)} | failed: {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        import traceback
        traceback.print_exc()
        code = 1
    sys.stdout.flush()
    sys.exit(code)

# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the two installable packages from the single source in ``addon/``.

    python scripts/build.py [--blender "C:/path/to/blender.exe"]

Writes to ``dist/``:

* ``game_character_all_in_one.py`` - the standalone add-on file (a plain copy of
  ``addon/__init__.py``; Blender reads its ``bl_info`` block).
* ``game_character_all_in_one-<version>.zip`` - the extension package, built by
  Blender's own ``extension build`` command so the manifest is validated.

The ZIP step needs Blender. Pass ``--blender``, set the ``BLENDER`` environment
variable, or have ``blender`` on the PATH; without it only the .py is written.
"""

import argparse
import ast
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "addon")
DIST = os.path.join(ROOT, "dist")
STANDALONE_NAME = "game_character_all_in_one.py"


def source_version():
    with open(os.path.join(SOURCE, "__init__.py"), encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "bl_info":
            return ".".join(str(part) for part in ast.literal_eval(node.value)["version"])
    raise SystemExit("bl_info was not found in addon/__init__.py")


def manifest_value(key):
    with open(os.path.join(SOURCE, "blender_manifest.toml"), encoding="utf-8") as handle:
        match = re.search(rf'^{key}\s*=\s*"([^"]+)"', handle.read(), re.MULTILINE)
    if not match:
        raise SystemExit(f"'{key}' was not found in blender_manifest.toml")
    return match.group(1)


def find_blender(explicit):
    for candidate in (explicit, os.environ.get("BLENDER"), shutil.which("blender")):
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--blender", help="path to the Blender executable (for the extension ZIP)")
    arguments = parser.parse_args()

    version = source_version()
    if manifest_value("version") != version:
        raise SystemExit(f"Version mismatch: bl_info says {version}, "
                         f"blender_manifest.toml says {manifest_value('version')}.")

    os.makedirs(DIST, exist_ok=True)
    standalone = os.path.join(DIST, STANDALONE_NAME)
    shutil.copyfile(os.path.join(SOURCE, "__init__.py"), standalone)
    print(f"Wrote {standalone}")

    blender = find_blender(arguments.blender)
    if not blender:
        print("Blender was not found: skipped the extension ZIP.")
        return 0
    archive = os.path.join(DIST, f"{manifest_value('id')}-{version}.zip")
    if os.path.isfile(archive):
        os.remove(archive)
    result = subprocess.run([blender, "--command", "extension", "build",
                             "--source-dir", SOURCE, "--output-filepath", archive])
    if result.returncode != 0 or not os.path.isfile(archive):
        raise SystemExit("Blender could not build the extension ZIP.")
    print(f"Wrote {archive}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

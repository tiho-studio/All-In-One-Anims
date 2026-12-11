# Contributing

**Game Character All in One** is a free Blender add-on by [tiho.studio](https://tiho.studio/). Bug reports, test results with real characters and fixes are welcome.

## Reporting a problem

Open an [issue](https://github.com/tiho-studio/All-In-One-Anims/issues) with:

- the text from **Copy Report** in the Results section of the panel;
- your Blender version and operating system;
- the tools that made the character and the animation files (for example Character Creator 4 and Cascadeur);
- what you expected and what you got.

Please do not attach characters or animations you are not allowed to share.

Reports about files from Character Creator, AccuRig and Cascadeur, and about imports into Unity and Unreal Engine, are especially useful, because those have not been tested yet.

## Working on the code

You need Blender 5.3 or newer and Python 3.

```text
git clone https://github.com/tiho-studio/All-In-One-Anims.git
cd All-In-One-Anims
```

Run the tests (the first run generates the test characters, which takes a few seconds):

```text
blender -b --factory-startup --python tests/run_tests.py
```

Build the installable files and test installing them:

```text
python scripts/build.py --blender <path to blender>
set BLENDER_USER_RESOURCES=<an empty temporary folder>
blender -b --factory-startup --python tests/test_install.py
```

To try your changes by hand, install `dist/game_character_all_in_one.py` in Blender.

## Rules

- [AGENTS.md](AGENTS.md) lists the branding, privacy and behaviour rules. They apply to every change.
- `addon/__init__.py` is the only copy of the add-on code.
- Add a test for every change in behaviour. A fix needs a test that fails without it.
- Say only what you ran. If you could not test something, write that in the pull request.
- Keep messages and tooltips in plain words for artists.

## Pull requests

- One topic per pull request.
- Describe what changed and how you tested it, with the Blender version.
- If the panel changed, include new screenshots made with `scripts/capture_screenshots.py`.

By contributing you agree that your contribution is licensed under the [GPL-3.0-or-later](LICENSE).

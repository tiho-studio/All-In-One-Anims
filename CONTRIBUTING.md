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

## Working on the documentation

The Markdown files in `docs/`, `README.md` and `CHANGELOG.md` are the source. The offline manual, `docs/manual/index.html`, is built from them and committed so that a downloaded copy of the repository can be read without internet:

```text
python -m pip install markdown==3.10.2
python scripts/build_docs.py
```

The build fails on a broken link or a missing image. CI fails if the committed manual is out of date. `python scripts/build_docs.py --standalone <file>` writes a single HTML file with the pictures embedded, for attaching to a release.

The pictures show a real Mixamo character; how to make them again is in [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md#documentation-pictures).

## Rules

- [AGENTS.md](AGENTS.md) lists the branding, privacy and behaviour rules. They apply to every change.
- `addon/__init__.py` is the only copy of the add-on code.
- Add a test for every change in behaviour. A fix needs a test that fails without it.
- Say only what you ran. If you could not test something, write that in the pull request.
- Keep messages and tooltips in plain words for artists.
- Never edit `docs/manual/index.html` by hand; edit the Markdown and rebuild it.
- Be kind; see the [code of conduct](CODE_OF_CONDUCT.md).

## Pull requests

- One topic per pull request.
- Describe what changed and how you tested it, with the Blender version.
- If the panel changed, include new pictures made as described in [Documentation pictures](docs/TECHNICAL_DOCUMENTATION.md#documentation-pictures).

By contributing you agree that your contribution is licensed under the [GPL-3.0-or-later](LICENSE).

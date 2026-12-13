# Installation

**Game Character All in One** is a free Blender add-on by [tiho.studio](https://tiho.studio/).

**Requirements:** Blender 5.3 or newer. Blender's own FBX add-on must be enabled, which it is by default. Older Blender versions have not been tested.

## Which file to download

Both files hold the same add-on. Pick one. They are attached to the [latest release](https://github.com/tiho-studio/All-In-One-Anims/releases/latest); older versions are on the [Releases page](https://github.com/tiho-studio/All-In-One-Anims/releases). The link [game_character_all_in_one.py](https://github.com/tiho-studio/All-In-One-Anims/releases/latest/download/game_character_all_in_one.py) always downloads the newest version.

| File | Use it when |
|---|---|
| `game_character_all_in_one.py` | You want the simplest install. This is the usual choice. |
| `game_character_all_in_one-2.1.1.zip` | You prefer Blender's extension system (**Get Extensions**). Do not unzip it. |

Do not install both. Two copies cannot be enabled at the same time; the second one refuses to load and tells you why.

## Install the .py file

1. Open Blender and choose **Edit > Preferences**.
2. Click **Add-ons** on the left.
3. Click the **⌄** button at the top right and choose **Install from Disk...**

   ![Preferences, Add-ons section, with the Install from Disk menu entry](screenshots/01_preferences_install_from_disk.png)

   *Preferences > Add-ons > Install from Disk.*

4. Select `game_character_all_in_one.py` and click **Install Add-on**.

   ![Blender's file browser with the add-on file selected](screenshots/02_select_addon_file.png)

   *Selecting the downloaded file.*

5. Type `Game Character` in the search box and tick the checkbox next to **Game Character All in One**.

   ![The add-on enabled in Preferences, showing tiho.studio as maintainer and website](screenshots/03_addon_enabled_tiho_studio.png)

   *The add-on enabled. Preferences shows the maintainer, tiho.studio, and a link to the website.*

6. Close Preferences. In the 3D Viewport press **N** and click the **All in One FBX Character** tab.

   ![The 3D Viewport sidebar with the All in One FBX Character tab open](screenshots/04_sidebar_panel.png)

   *The panel, before any file is chosen.*

## Install the extension ZIP

1. **Edit > Preferences > Get Extensions**.
2. Click the **⌄** button at the top right and choose **Install from Disk...**
3. Select `game_character_all_in_one-2.1.1.zip`. It is enabled when the install finishes.

## Update

Install the new file the same way. Blender replaces the old one. Then restart Blender so the new code is the only one in memory.

## Remove

**Edit > Preferences > Add-ons**, search for `Game Character`, open the entry with the arrow on its left and click **Uninstall**. Extensions are removed from **Get Extensions** in the same way.

## Coming from version 2.0.0 or 2.0.1

The old file was named `Game_Character_All_in_One_v2_0_1.py`. Because the name contained the version, Blender treats it as a different add-on.

1. In **Preferences > Add-ons**, find the old **Game Character All in One** and click **Uninstall**.
2. Restart Blender.
3. Install `game_character_all_in_one.py` as described above.

The file name no longer changes between versions, so later updates replace the add-on in place.

Paths you had entered in a saved `.blend` file (character, animation list, output) are kept. These old options no longer exist:

| Option in 2.0 | In 2.1 |
|---|---|
| Clear Scene Before Import | Removed. The merge runs in a temporary scene, so nothing needs clearing and nothing of yours is deleted. |
| Delete Imported Animation Rigs | Always done. |
| Export Character Objects Only | Always done. |
| Skip Animations with Unmatched Bones | Now **Skip Incompatible Clips**, which checks more than bone names. |
| Force Start/End Keying | Always on. |
| Keep Actions Saved | Replaced by **Keep Result for Review**. |
| Bake Sampling Step | Fixed at one sample per frame. |
| Print Log to Console | Replaced by the **Results** panel and **Copy Report**. The log is still printed to the console. |

Clips with a different frame rate used to be skipped. They are now resampled unless you choose otherwise in **Advanced Settings**.

## If the FBX importer is missing

The add-on uses Blender's own FBX importer and exporter. If Blender reports that they are not available, open **Preferences > Add-ons**, search for `FBX` and enable **FBX format**.

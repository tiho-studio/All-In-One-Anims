# Security and privacy

**Game Character All in One** is a free Blender add-on by [tiho.studio](https://tiho.studio/).

## What the add-on does on your computer

- It reads the FBX files you choose. It never changes them.
- It writes the output FBX you choose, first to a temporary file next to it (`name.gcaio_tmp.fbx`), which it removes or renames when it is done.
- It makes no network requests. There is no telemetry, analytics, advertising or update check.
- It opens one web page, [https://tiho.studio/](https://tiho.studio/), and only when you click the **tiho.studio** button.

The automated tests check that the source imports no network module and that a full export opens no browser. See [Test results](docs/TEST_RESULTS.md).

## Supported versions

| Version | Supported |
|---|---|
| 2.1.x | Yes |
| 2.0.x and older | No. Please update; see [Installation](docs/INSTALLATION.md#coming-from-version-200-or-201). |

## Reporting a problem

If you find a way the add-on could harm a user's files or privacy, please report it privately through GitHub: on the repository page open **Security > Report a vulnerability**. If that option is not available, open an issue that says only that you found a security problem and how to reach you, without the details.

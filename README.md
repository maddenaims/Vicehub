# Vicehub

A Windows desktop app that keeps your PC launchers, saves, mods, settings and gameplay recordings in one place.

Vicehub does not include or download the game, any launcher, or any mods. It organizes what you already have installed.

## Features

- **Launchers:** open every setup from one window, with your own photos, themes and wallpaper.
- **Saves:** see each launcher's save slots with mission and completion percentage, keep copies in the hub, and load a save into another launcher.
- **Mods:** browse gta6-mods.fr, keep mod ZIPs in a library, and install or remove them per launcher. Files that get replaced are backed up first.
- **Mods from GitHub:** add a mod from its GitHub link, check for newer releases, and update it in every launcher at once.
- **Settings:** edit launcher and mod config files, and save them as presets.
- **Shared sync:** share mod files between compatible launchers.
- **Recordings:** group OBS recordings by launcher, show matching CapFrameX FPS data, and trim clips.

## Requirements

- Windows 10 or 11, 64-bit
- Python 3.12 or newer
- Microsoft Edge WebView2 Runtime (already included in Windows 11)

The installer checks for both and offers to install what is missing. These are optional:

- [OBS Studio](https://obsproject.com/) and [CapFrameX](https://www.capframex.com/) for the Recordings page
- ffmpeg for trimming clips: `winget install Gyan.FFmpeg`

## Install

1. On this page, choose **Code > Download ZIP**, then extract the whole ZIP.
2. Double-click **Install.cmd**. Windows may ask you to confirm, because the file came from the internet.
3. In Vicehub, click **Find launchers**, or add one yourself with **+ Add launcher**.

The app goes in `%LOCALAPPDATA%\Programs\Vicehub`, with a Start menu shortcut. It doesn't need administrator rights. To choose another folder, run this in PowerShell from the extracted folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -InstallDir "D:\Apps\Vicehub"
```

**Update:** Vicehub checks GitHub for a new version when you open it, at most every 6 hours. Click **Update and restart** when it offers one, or **Check for updates** at the bottom of the window. Your data is kept, and if the update fails your previous version is restored. Version 1.0.0 can't do this: close it, download the new ZIP and run `Install.cmd` once, with the same `-InstallDir` if you used one.

**Uninstall:** run `uninstall.ps1` from the install folder. It keeps your `data` folder unless you add `-RemoveData`.

## Launchers it recognizes

**Find launchers** looks beside Vicehub, in Downloads, Desktop and Documents, and in the `Games` folder on each drive. You can also give it a specific folder.

| Launcher | Detected |
| --- | --- |
| VODKA | Saves, mods, settings |
| Larp More Better | Saves, mods, settings |
| Victory Suspect | Saves, mods, settings |
| Americas | Settings. Set the save folder of the runner you use yourself |

You can add any other `.exe`, `.cmd` or `.bat` launcher and choose its folders. Every path can be changed under **Launchers > Settings**.

## Good to know

- **Close the game and its launcher** before importing saves, installing mods or editing settings.
- **Mod sync is off by default.** Turn it on only for launchers whose mods are compatible with each other.
- **Recording automation is off by default.** The Recordings page has options to move each new OBS recording into a folder per launcher, to open OBS and CapFrameX when you launch a game, and to start FPS captures together with OBS. The last one moves CapFrameX's capture hotkey from F8 to Control+Shift+F8. The move option applies to every new OBS recording made while the hub is open, not only GTA.
- **The F8 message** expects F8 to be your recording hotkey in OBS. You can turn off the message, its sound and the REC badge.
- **Importing a save replaces that slot** in the launcher. The launcher's current saves are backed up in the hub first.

## Mods from GitHub

In **Browse Mods** or **Mod library**, click **Add from GitHub** and paste a repository or release link. The hub uses ZIP and ASI files from the repository's releases. If there are none, it uses the current source files. For a mod you already have, open it in the library and click **Connect to GitHub**.

- **Checking:** the hub checks when you open the Mod library, at most every 6 hours, or when you click **Check for updates**. It never installs an update until you ask it to.
- **Updating:** close the game and launcher first. Settings files you edited are kept, and every replaced file is backed up. If one launcher can't be updated, nothing is changed for that mod.
- **Going back:** use **Choose version** to pick an older release.

Only public repositories work. GitHub allows about 60 checks an hour without an account.

## Your data

Everything the hub stores is in the `data` folder inside the install folder. Back up that folder to keep your hub saves, mod library and presets. Replaced files are in `data/backups`, each with an `origin.txt` that says where it came from.

The app runs a small local service that only your own PC can reach (`127.0.0.1`). It goes online only for what you open under Browse Mods, mod downloads, and update checks for Vicehub and for mods you added from GitHub. There is no account or tracking.

## Development

The service uses only Python's standard library. The window is `Desktop.cs`, built with the C# compiler included in Windows:

```powershell
powershell -ExecutionPolicy Bypass -File ".\Build Desktop.ps1"
```

```powershell
python -m unittest discover tests
```

To release a version, change `VERSION` and `CHANGELOG.md`, push, then push a matching tag such as `v1.2.0`. Installed copies offer the newest tag.

To run it in your browser without building the window, use `python server.py`.

## Disclaimer

Vicehub is an unofficial fan project. It is not affiliated with or endorsed by Rockstar Games, Take-Two Interactive, or the makers of the launchers, mods and tools named here. Grand Theft Auto and GTA are trademarks of Take-Two Interactive. You are responsible for having the right to use the game files and mods on your PC.

## License

[MIT](LICENSE). Bundled components keep their own licenses, listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

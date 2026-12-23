# Vicehub

A Windows desktop launcher to organize Xbox compatibility layers, saves, mods, settings, and gameplay recordings in one place.

Vicehub does not include or download games. You can import mods and install supported launchers separately.

## Features

- **Compatibility Layers & Launchers:** organize and launch every Xbox compatibility layer setup from one window, with custom artwork themes, wallpapers, and a seamless launch splash screen.
- **Saves:** view each setup's save slots, keep snapshots in a local save vault, and transfer saves between compatible setups with automatic backups.
- **Mods:** keep mod ZIPs and installers in a local library, and install or remove them per compatibility layer. Replaced files are backed up first.
- **Mods from GitHub:** add a mod from its GitHub link, check for newer releases, and update it across setups at once.
- **Settings:** edit compatibility layer and mod config files, and save them as reusable presets.
- **Shared sync:** sync saves, settings, and compatible mod files across setups.
- **One-key recorder:** record gameplay or save a replay clip without opening or setting up OBS.
- **Send clips to friends:** share a clip with a one-time code. Neither of you sees the other's IP address.
- **Recordings:** group OBS recordings by setup, show matching CapFrameX FPS telemetry, edit on a timeline, and export clips.

## Requirements

- Windows 10 or 11, 64-bit
- Microsoft Edge WebView2 Runtime (already included in Windows 11)
- No separate Python install required when using the Windows installer or portable standalone ZIP

Optional tools:

- The built-in recorder downloads its own private copy of OBS when you set it up. You can also use your own [OBS Studio](https://obsproject.com/) and [CapFrameX](https://www.capframex.com/) for FPS data
- ffmpeg for trimming and exporting clips: `winget install Gyan.FFmpeg`

## Install

1. Go to **Releases** and download **Vicehub-Setup-\<version\>.exe** (Windows installer) or **Vicehub-Standalone-\<version\>.zip** (portable).
2. Run the installer, or extract the portable ZIP and double-click **Vicehub.exe**.
3. In Vicehub, click **Find launchers**, or add a compatibility layer yourself with **+ Add launcher**.

**Update:** Vicehub checks GitHub for a new version when you open it, at most every 6 hours. Click **Update and restart** when it offers one, or **Check for updates** at the bottom of the window. Your data is kept, and if the update fails your previous version is restored.

**Uninstall:** run `uninstall.ps1` from the install folder (or uninstall from Windows Settings). Your `data` folder is preserved unless you pass `-RemoveData`.

## Compatibility layers it recognizes

**Find launchers** looks beside Vicehub, in Downloads, Desktop and Documents, and in the `Games` folder on each drive. You can also give it a specific folder.

| Setup | Detected |
| --- | --- |
| VODKA | Saves, mods, settings, automatic update checks |
| Larp More Better | Saves, mods, settings, automatic update checks |
| Victory Suspect | Saves, mods, settings |

You can add any other `.exe`, `.cmd` or `.bat` compatibility layer launcher and choose its folders. Every path can be changed under **Settings**.

## Good to know

- **Close the running session and launcher** before importing saves, installing mods, or editing settings.
- **Mod sync is off by default.** Turn it on only for compatibility layers whose mods are compatible with each other.
- **Recording automation is off by default.** The Recordings page has options to move each new OBS recording into a folder per setup, open OBS and CapFrameX on launch, and start FPS captures together with OBS. The last one moves CapFrameX's capture hotkey from F8 to Control+Shift+F8.
- **The F8 message** expects F8 to be your recording hotkey in OBS. You can turn off the message, its sound, and the REC badge.
- **Importing a save replaces that slot** in the target setup. Current saves are backed up in the hub first.

## My mods and trainers

Open **My mods** to switch mods on or off per launcher and tick **VISE Menu** (F8) or **Kerosene** (F4). On Home, **Use no mods** starts the game once without any.

## Mod loadouts

Loadouts live under **Advanced mods**. Choose **New loadout** in **Browse Mods**, select a launcher, then use **Save & browse mods**. Add packages with the plus button and choose **Review & apply**. The same list can be used on another launcher.

See [Using mod loadouts](MOD-LOADOUTS.md) for dependency installation, file checks, and recovery.

## Mods from GitHub

In **Browse Mods** or **Mod library**, click **Add from GitHub** and paste a repository or release link. The hub uses ZIP and ASI files from the repository's releases. If there are none, it uses the current source files. For a mod you already have, open it in the library and click **Connect to GitHub**.

- **Checking:** the hub checks when you open the Mod library, at most every 6 hours, or when you click **Check for updates**. It never installs an update until you ask it to.
- **Updating:** close the active session first. Settings files you edited are kept, and every replaced file is backed up.
- **Going back:** use **Choose version** to pick an older release.

Only public repositories work. GitHub allows about 60 checks an hour without an account.

## Your data

Everything the hub stores is in the `data` folder inside the install folder. Back up that folder to keep your hub saves, mod library, and presets. Replaced files are in `data/backups`, each with an `origin.txt` that says where it came from.

The app runs a small local service that only your own PC can reach (`127.0.0.1`). It goes online only for mod browsing/downloads, update checks, setting up the recorder or clip sharing, and sending or receiving a clip. There is no account or tracking.

## Development

The service uses only Python's standard library. The window is `Desktop.cs`, built with the C# compiler included in Windows:

```powershell
powershell -ExecutionPolicy Bypass -File ".\Build Desktop.ps1"
```

```powershell
python -m unittest discover tests
```

To release a version, follow [RELEASING.md](RELEASING.md). Installed copies offer the newest tag.

To run it in your browser without building the window, use `python server.py`.

## Disclaimer

Vicehub is an independent open-source project. It is not affiliated with or endorsed by Microsoft, Xbox, or the makers of the compatibility layers, mods, and tools named here. You are responsible for having the right to use the software, files, and mods on your PC.

## License

[MIT](LICENSE). Bundled components keep their own licenses, listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

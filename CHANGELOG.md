# Changelog

## 2.10.0

- NEW: One-tap mod installs and downloads work much better.
- Updating repairs mods that an older version installed wrongly.
- NEW: Record only game sound, and see sound levels while you record.
- NEW: Tick several clips and delete them all at once.
- Fixes: AMER mods with ray tracing off; spots darner, CoroQ and LarpCity.

More details: https://github.com/maddenaims/Vicehub/releases/tag/v2.10.0

## 2.9.0

- NEW: My mods. Flip a switch to turn a mod on or off.
- NEW: Tick a box to use VISE Menu (F8) or Kerosene (F4) trainers.
- The "Safe" button is now "Use no mods".
- "Use no mods" now works with Larp More Better.
- Loadouts moved off Home. Saved lists are under Advanced mods.

More details: https://github.com/maddenaims/Vicehub/releases/tag/v2.9.0

## 2.8.0

- NEW: Record your game with one key. Press = to start and stop.
- NEW: Send clips to friends. You get a code, they type it in.
- Clicking a button a bunch of times no longer breaks things.
- You can now delete recordings. They go to the Recycle Bin.

More details: https://github.com/maddenaims/Vicehub/releases/tag/v2.8.0

## 2.7.9

- Generate word-by-word English captions for timeline video clips. The first use downloads about 55 MB of speech recognition files. Audio stays on your PC.
- Correct words, set group breaks and clear times, and choose single words, building phrases or whole groups.
- Customize font, size, placement and entrance animations. Captions are included in exported videos.
- Save your place with Ctrl+S or Save project. Switching projects remembers your playhead, selection, zoom, FPS overlay settings and export name.
- Keep your chosen theme after updates. The theme picker opens automatically only on first setup.

## 2.7.8

- See patch notes in the update window, then choose Update and restart or Update later.
- Switch between published ViceHub versions in Settings > Hub & API.
- Find and edit recordings without launcher or FPS data, including videos saved directly in Videos and Videos/Captures.
- Install FasterMP p11 from the direct mod download with SHA-256 verification.

## 2.7.7

- Start AMER directly in Standard GPU mode using its saved game folder or ViceHub's configured folder. Legacy and No-RT modes still open AMER.
- Recognize AmerAsli.exe and report disabled mods, mismatched mod folders and missing VISE startup files in Check Mods.

## 2.7.6

- Retry VODKA archive downloads with Windows curl over IPv4 when Windows reports error 10049.

## 2.7.5

- VODKA installs and updates now use [GTAHub releases](https://git.gtahub.st/skuza/vodka/releases). Existing profiles using the old default link migrate automatically.

## 2.7.4

- Install AMER from the Launchers screen for low-VRAM graphics cards (~6 GB). Open AMER and select your game folder on first launch. Find launchers also detects existing AMER installations.

## 2.7.3

- Removing a downloaded mod from the Master Mod List now deletes its archive and extracted files from the ViceHub library after confirmation. Mods in saved loadouts or installed on launchers stay protected.
- Browse Mods recognizes GitHub and GTAHub repositories and selects matching release ZIPs. For GTA6-Mods downloads, complete any verification inside ViceHub. The app imports the ZIP when the site delivers it.
- Vodka installs and updates use git.gtahub.st/skuza/vodka and select vodka-win64.zip.

## 2.7.2

- Apply a loadout to install missing ViceHook, ViceLua, ViceLuau, VISE and VI Radio dependencies from their official GitHub releases. ViceHub selects the Windows runtime and verifies required files.
- ViceHub checks managed dependencies for updates when you apply a loadout, normally once every six hours. Update packages shared by multiple launchers in Mod Library.
- If Windows cannot recycle a launcher folder, ViceHub tries to move it to data/removed-launchers and shows the recovery path. If the move fails, the launcher stays listed.

## 2.7.1

- Correct the release version mismatch that prevented in-app updates from older versions, including 2.2.0.
- A one-time invitation explains loadouts and automatic dependency checks. Choose Create loadout to open your mod library.
- Use the same list on any launcher. Saving the same name updates the list, including compatible VISE and ViceHook copies.

- Check mods and the loadout preview now detect missing VISE shared scripts and UI assets when the library contains a matching VISE core.
- Restore missing files from the local bundle while preserving existing scripts and custom assets. This fixes missing menu and prompt helpers for mods such as VICEHUSTLING and Agii's Euphoria.
- Create a loadout in Browse Mods, add packages, and review the destination launcher and required components before applying.
- Choose a compatible copy when a list mixes VISE-only and ViceHook-only mods. Keep the original list intact.
- Check installed files from Home. Repair from verified library copies, choose another GitHub or GTAHub release, import a ZIP, or remove a mod from the list.
- Restore the VISE compatibility bridge when the library contains a matching core. Recognize Apple Music VI's bundled AppleRadio.dll without requesting standalone VI Radio.
- Protect edited settings and existing files when switching launchers. Warn about shared folders, stale previews, and missing requirements before play.

Close the game and Vicehub before upgrading. Keep your existing data folder. File checks cannot confirm in-game behavior.

## 2.6.3

- **Preserve Active Framework Loader on Loadout Apply (`mod_profiles.py`)**: Fixed `apply_loadout()` uninstalling the active framework loader (`VISE` or `ViceHook`) when applying a loadout on the same framework (`framework_changed == False`) that does not explicitly list the loader package. The active loader is now kept intact whenever `target_fw` is `'any'` or matches the loader's framework.

## 2.6.2

- **VISE Bundle Wrapper Folder Auto-Stripping (`mod_manager.py`)**: Automatically strips single top-level wrapper directories (such as `VISE-Runner-Bundle-0.9.7-windows-x64/`) when installing VISE packages so `xinput1_4.dll`, `vise_core.dll`, `ViceHook.dll`, `vise.ini`, `profiles\`, and `plugins\` deploy directly into the runner's `bin\` directory alongside `larp.exe`.
- **VISE Routing Fix for Loose Files on `bin\` Runners (`mod_manager.py`)**: Fixed `plan_with_compat()` validating non-plugin loose files (such as `README.md` and `licenses\`) against `bin\` instead of `mods\`, which previously caused `Linked destination paths are unsupported.` when installing VISE-routed mods like Apple Music VI on LarpMoreBetter.

## 2.6.1

- **GTAHub (`lucia.st`) Download Redirect Support & Clearer Host Errors (`mod_manager.py`)**: Allowlisted **`lucia.st`** so GTAHub release asset downloads follow redirects cleanly without failing, and updated `url_ok()` to include the rejected `scheme://host[:port]` in error messages when a host isn't supported.
- **Auto-Add Link Imports to Master Mod List (`github_mods.py`, `server.py`)**: Any non-installer mod added via GitHub, GTAHub, or direct link is now automatically added to the **Master Mod List** alongside the Mod Library.
- **Instant Home Page Loadout Switching & Clean Labels (`index.html`)**: Selecting a loadout (or **Vanilla**) on a Home launcher card now applies immediately with no confirmation popup, shows just the loadout name (instead of `Mods: Custom (X active)` or framework/count clutter) while remembering the active selection per launcher, and displays a compact ready-to-launch status line (`✓ All mods loaded successfully`, `✓ Ready to launch (Vanilla)`, or `⚠ Ready (X skipped)` with tooltip details).
- **Browse Mods `+` Auto-Download & Git/ZIP Prompt (`browse.js`, `github.js`, `server.py`)**: Clicking **`+`** in **Browse Mods** now reuses the existing single library copy when already downloaded, automatically downloads direct ZIPs into your library when available, or prompts you to **Link Git / GTAHub (recommended)** for update tracking or **Import ZIP**, attaching the package straight to your selected loadout instead of leaving pending stubs.

## 2.6.0

- **VISE-First Default Setup & One-Click `+ Enable VISE` (`index.html`, `settings.js`, `mod_manager.py`, `mod_profiles.py`, `browse.js`)**: Fresh/Vanilla launchers now feature a one-click **`+ Enable VISE`** button on Home cards and in Settings → Launchers (restoring from launcher stash, installing from Mod Library, or downloading from GitHub). VISE is now the recommended default framework across compatibility checks, dependency installs, and Loadout Builder (`VISE (all mods)`), running both VISE mods and ViceHook `.asi` mods via VISE's built-in compatibility bridge while keeping standalone ViceHook as an optional fallback.
- **In-Launcher Framework Stashing & Auto-Swapping + LMB `bin\` Support (`mod_manager.py`, `mod_profiles.py`, `server.py`, `index.html`)**: Switching between **VISE**, **ViceHook**, and **Vanilla** loadouts on any launcher now automatically stashes incompatible loader DLLs and configs inside `<launcher>\.vicehub-stash\{vicehook,vise}\` and swaps them back seamlessly—preserving custom `vise.ini` / `ViceHook.ini` edits, re-routing shared mods cleanly, and supporting LarpMoreBetter's `bin\` runner layout (`bin\vise_core.dll`, `bin\plugins\`, `bin\scripts\`) as well as cross-launcher loadouts directly from the Home dropdown.
- **Simplified Mod Library Vertical Tile Layout (`browse.js`, `index.html`)**: Streamlined the **Mod Library** tab into a clean vertical tile list with compact **`Mods`**, **`Loadouts`**, and **`Master List`** tabs, inline compatibility/status pills, and quick actions.
- **GTAHub (`git.gtahub.st`) Mod Links & Update Checks (`github_mods.py`, `github.js`, `mod_manager.py`, `browse.js`)**: Added full Gitea/Forgejo API support for **`git.gtahub.st`** repositories alongside GitHub (`+ GitHub / GTAHub` button), including release asset downloads, source archive fallback, update checks, and patch notes.

## 2.5.0

- **Create & Edit Mod Loadouts + Drag-and-Drop Master Mod List (`mod_profiles.py`, `browse.js`, `server.py`)**: Build new loadouts from scratch or edit existing ones in a side-by-side Loadout Builder modal with a drag-and-drop drop zone, **Copy installed**, **Clear (Vanilla)**, compatibility warnings, and queued mod tracking. The new **Master Mod List** automatically collects every mod used in at least one loadout plus any mods queued from **Browse Mods** (`data/mod-master-list.json`), letting you drag mods straight into any loadout or add them in one click.
- **Direct-to-Loadout Browsing & Circular `+` Button (`browse.js`, `site_browser.py`)**: Added an **`+ Add to:`** dropdown on **Browse Mods** defaulting to **Master Mod List**, or pick any saved loadout to add mods directly into it (inherently adding them to the Master Mod List too). Replaced the text chip with a larger circular **`+`** button (turns green with **`✓`** when added).
- **ViceHook / VISE Requirement Badges in Browse Mods (`site_browser.py`, `browse.js`)**: Automatically detects `ViceHook`, `VISE`, and `ViceHook + VISE` mentions on catalogue cards and mod detail pages with word-boundary matching and displays compact badges directly on mod tiles and inside the detail modal.
- **Browse Mods Global Sorting & Full Tile Metrics (`browse.js`)**: Added a **Sort by** dropdown (**Latest updates**, **Best rated**, **Most liked**, **Downloads**) that sorts across loaded catalogue pages (up to 20 pages) and updated each mod tile with a version pill plus right-aligned rating, likes, and downloads icons.
- **Mod Update Patch Notes Popup (`github_mods.py`, `github.js`, `server.py`)**: Captures release notes (`body`) and publish dates during update checks (with live fallback via `GET /api/mod-patchnotes?mod=<id>` and Browse Mods changelog tab) and adds a **Patch notes** / **Notes** button that opens a compact Markdown popup window with an external release link and **Update now** button.
- **Homepage Launcher Card Loadout Dropdown (`index.html`, `mod_profiles.py`)**: Added a **Loadout** dropdown directly on each Home launcher card to switch between saved loadouts, **Vanilla (no mods)** (safely removes tracked hub mods while stashing edited configs), or jump to loadout management.
- **Responsive Default & Minimum Window Size (`Desktop.cs`, `Vicehub.exe`)**: Targets a `1760×1082` outer window size (`1744×1043` client) as both the default and minimum size on 1440p, ultrawide, and 4K displays, while automatically clamping to the active monitor's `WorkingArea` (and updating on monitor moves or `DisplaySettingsChanged`) so smaller laptops, 1080p taskbars, and high-DPI setups never clip off-screen.

## 2.4.0

- **Image & Thumbnail Studio + Pixel Object Removal Suite (`image_editor.js`, `image_inpaint.py`, `recordings.js`, `server.py`)**: Upgraded the screenshot editor into a full studio with multi-aspect canvas presets (`16:9`, `9:16`, `1:1`, `21:9`), one-click thumbnail templates, reusable custom layouts, 7 color-grade presets, a 16-item Gaming & Vice Sticker/Badge Pack (vector arrows, retro sun/palm, LIVE/NEW/4K/FPS/RT/VS badges), FPS telemetry cards pulling live CapFrameX stats, 40-step Undo/Redo, layer visibility/locking/blend modes, magnetic center snapping, YouTube safe-zone overlay, and PNG/JPEG/WebP + clipboard export.
- **Magic Remove, ✨ AI Gen Fill (Local SDXL GPU), Clone Stamp, Pixel Eraser & Box/Lasso Select**: Brush over HUD elements, watermarks, or unwanted objects to remove and reconstruct the background using either the zero-dependency built-in Canvas Patch Fill or an optional local Python/AI backend (`image_inpaint.py` using prebuilt Python 3.14 binary wheels for one-click OpenCV C++ Telea/Navier-Stokes or LaMa Neural AI via ONNX Runtime). For prompt-based generative replacements, use **✨ AI Gen Fill** to paint or Box/Lasso select a region, describe what to generate, and render locally on NVIDIA CUDA GPUs with one-click SDXL GPU setup (`+ Install SDXL GPU`). Also includes Clone Stamp (`Alt+Click`), feathered Pixel Eraser, and Box/Lasso Select with Delete, Magic Fill, AI Gen Fill, Invert, and Crop.
- **Smart Mod Dependency Checks (`mod_manager.py`, `browse.js`, `server.py`)**: Detects required frameworks and libraries (`ViceHook`, `VISE`, `ViceLuau`, `ViceLua`, `vi_radio`) before installing mods, flags missing prerequisites in the install plan, and offers one-click installation from the local Mod Library or GitHub.
- **Launcher Update File-Diff Preview & One-Click Rollback (`launcher_updates.py`, `launcher_updates.js`, `server.py`)**: Preview upstream release notes and exact overwritten, new, and protected files before applying a compatibility-layer update, with automatic pre-update rollback snapshots and one-click Rollback if a build breaks mods.
- **Shader Cache Cleaner & Storage Manager in Doctor (`diagnostics.py`, `diagnostics.js`, `server.py`)**: One-click clearing of stale NVIDIA, DirectX, AMD, and per-launcher shader caches plus a disk-usage breakdown for backups, mod archives, saves, and recordings with safe cleanup.
- **Optional GitHub Personal Access Token (`fastermp.py`, `settings.js`, `server.py`)**: Add an optional local GitHub token in **Hub settings** (stored locally in `data/github-token.txt` and excluded from Hub Backup ZIPs) to raise GitHub API rate limits from 60 to 5,000 requests/hour.
- **Browse Mods Markdown Rendering Fix (`browse.js`)**: Cleanly renders Markdown formatting in mod descriptions and comments inside the hovering detail modal.

## 2.3.0

- **Browse Mods Expanding Hovering Detail Panel & Apple-Style Radial Preloader**: Clicking a mod card on **Browse Mods** now overlays a frosted circular 12-spoke Apple-style radial spinner while mod details and the hero image preload, then smoothly expands the clicked card into a centered hovering detail panel over a blurred backdrop (close via outside click, top-right `×`, or `Esc`, with clean in-flight cancellation).
- **Mod Loadouts (Profiles), File-Level Conflict Inspector & Inline Mod Config Editor**: Save, rename, preview, and switch full mod sets per launcher in one click (automatically stashing and restoring locally edited mod configs), inspect and resolve overlapping mod files with persistent load-order ownership (`mod-load-order.json`), and edit, validate, save, or reset mod `.ini`/`.toml`/`.json`/`.xml`/`.cfg` files directly inside ViceHub.
- **Diagnostics, Automatic Crash Drawer, Safe Mode & System Doctor**: Automatically inspects crashes (exits under 25s or manual scans of `ViceHook.log`, `VISE.log`, launcher logs, `.dmp` dumps, and Windows Application Error Event Viewer) with one-click diagnostic report copying, adds **Launch in Safe Mode** (temporarily stashing mods and auto-restoring on exit), and introduces a **System Health Check (Doctor)** panel.
- **Playtime & Session History + CapFrameX Benchmark Compare**: Automatically tracks per-launcher playtime and session history via game exit hooks (displayed on Home cards and Tools & Health) and adds side-by-side CapFrameX benchmark comparison across 2–4 runs with Avg, 1% Low, and 0.1% Low FPS deltas.
- **Save Vault Version History, Tags, Notes & Pinning**: Keeps a rolling 5-revision history per auto-grabbed save slot (`data/saves/history/`) with one-click revision restore, plus save tagging, notes, pinning, and tag filtering.
- **Hub Backup & Restore Wizard, `Ctrl+K` Command Palette, Gamepad Navigation & System Tray**: Export and restore full hub `.zip` backups (config, saves, mods, loadouts, presets, and artwork with automatic pre-restore safety snapshots), navigate anywhere via global `Ctrl+K` Command Palette or controller/gamepad input, and minimize to a Windows System Tray icon on launch with automatic restore on game exit.

## 2.2.2

- **Automatic Cross-Launcher Save Grabbing**: Automatically pulls live save slots from all configured launchers into the ViceHub save vault on startup, when adding or configuring a launcher, after a game closes, and periodically while idle—making every launcher's saves immediately ready to play or import in any other launcher.
- **Content-Based Deduplication & Safe Updates**: Fingerprints save slot contents (SHA-256) so restoring or playing a hub save in another launcher never creates duplicate entries, updates existing auto-grabbed entries in place as slots progress (while preserving manually renamed saves), and respects deleted saves so they aren't automatically re-added until updated or manually grabbed.
- **Saves Page Auto-Grab Controls**: Added an **Auto-grab saves from launchers** toggle, last-synced status, one-click **Grab saves now** button, and **Auto-grabbed** vault badges on the **Saves** page.

## 2.2.1

- **ViceHook / VISE Mod Framework Compatibility System**: Automatically detects each launcher's active script framework (`ViceHook`, `VISE`, `Conflict`, or `None`) and classifies imported mods and loaders by binary and file markers (`ViceHook`, `VISE`, `ViceHook + VISE`, or `Universal`), with a manual per-mod compatibility override and reset in the Mod Library.
- **Conflict Detection, One-Click Fix & Framework Switching**: Surfaces framework badges on Home launcher cards and conflict banners in the Mod Library when duplicate loaders coexist, with one-click **Fix conflict** (backs up and removes duplicate `ViceHook.dll` from `mods\`) and safe framework switching.
- **Install-Time Compatibility Guard & Smart Routing**: Blocks incompatible mod installs and loader conflicts before extraction, automatically strips bundled `ViceHook.dll` when routing to a `VISE` setup, and adds framework filter pills to the Mod Library.

## 2.2.0

- **One-Click Launcher Installer & Hardware-Recommended Presets**: Install supported compatibility layers (Larp More Better and VODKA) directly from the Home dashboard with automatic Windows DXGI GPU/VRAM detection that selects recommended presets on fresh installs only—never modifying existing launcher configs or updates.
- **LMB-Aware One-Click Updater**: Updated the per-launcher updater to detect installed Larp More Better versions (`bin/version.json`), apply targeted drop-in updates (`-dropin-from-<version>.zip` and same-minor hotfix `-dropin.zip`) first, fall back to full or split (`.zip.001`–`.00N`) archives when needed, and preserve `lmb.toml`, `data/`, and `mods/`.
- **Launcher Card Photo Picker**: Added a photo picker on every Home launcher card to choose from built-in ViceHub artwork, reuse saved photos, upload a custom image, or clear the photo—and fixed card artwork staying visible while a game is running.
- **2D Drag-and-Drop Card Reordering**: Upgraded Home launcher card reordering to support full 2D grid positioning with left/right drop indicators and gap-tolerant hit detection.
- **Removed Americas Launcher**: Completely removed Americas launcher entries, discovery, and cache/log paths from ViceHub while keeping internal game process detection intact.

## 2.1.2

- **Stop Game Fix**: Fixed **Stop game** not terminating running processes—removed the post-splash click cooldown that could silently ignore immediate clicks, added Win32 process-level detection (`CreateToolhelp32Snapshot`) and direct-launch PID tracking so sessions can be stopped even before a window appears or during shader prewarming, and added a `TerminateProcess` fallback alongside `taskkill /T /F`.

## 2.1.1

- **Launch Splash Hide Fix**: Pressing **Esc** or clicking the launch splash screen now only hides the overlay visually while shader monitoring and **Left Shift** auto-continue keep running in the background—and **Esc** is swallowed while the splash is visible so it never passes through to stop or cancel the session or launcher.
- **Accidental Stop-Button Guard**: Added a short cooldown after dismissing the splash screen so an extra click over the Play/Stop button underneath won't accidentally stop the session.
- **FasterMP (SixM) Direct Launch & Splash**: **Boot & Join** on the FasterMP tab now launches straight into the engine (bypassing the VODKA launcher UI) with the full-screen launch splash and live running status sync.
- **Artwork Themes Update**: Updated the built-in artwork themes to use the clean landscape loading screen images from the launch splash collection.

## 2.1.0

- **Seamless Launch Splash & Auto-Continue**: Clicking **Play** now opens a full-screen borderless splash that randomly cycles **19 HD wallpapers** with smooth crossfades, monitors shader prewarming progress, waits for the continue screen, automatically presses **Left Shift** to enter the session, and fades out seamlessly.
- **Live Play / Stop Game Toggle**: Both the sidebar and Home hero **Play** buttons automatically toggle to **Stop game** whenever the window is open.
- **SixM / FasterMP Compatibility Notice**: Added a clear notice when installing SixM or launching SixM with LarpMoreBetter (LMB) advising users to use **VODKA** for multiplayer on the latest update.

## 2.0.0

- **Artwork Theme Picker (Initial Setup & Post-Update)**: First-time users and anyone updating to a new version now get a welcome theme picker featuring six curated themes paired with widescreen artwork (*Vice City Glass*, *Vice Neon*, *Leonida Keys*, *Sunset Blvd*, *Grassrivers*, and *Mount Kalaga*), with instant live background preview, one-click apply or keep-current, and an artwork switcher anytime in **Hub settings**.
- **Sidebar Play Button Alignment & Layout Fix**: Fixed the off-axis **Play** button in the sidebar with balanced vertical spacing, a flex-column sidebar layout that prevents nav/footer collisions, and an optically centered SVG play icon.
- **Home Dashboard & Active Launcher Workflow**: Streamlined **Home** around your active compatibility layer with one-click **Play ▶** in both the sidebar and hero card, quick shortcuts to FasterMP, Saves, Browse Mods, and Recordings, recent activity feed, and launcher reordering/deletion with Recycle Bin support in **Settings**.
- **Cross-Launcher Session Sync (`session_sync.py`)**: Automatic pre-launch check when switching compatibility layers to optionally import saves, settings, and mods from your last played setup—with automatic backups before overwriting.
- **FasterMP Improvements & VODKA Launch Reliability**: Expanded FasterMP server browsing, live status, and management tools, plus automatic `vodka.exe` CLI flag detection (`--prepare-mode` and console validation) for cleaner direct launches.

## 1.4.0

- **FasterMP Multiplayer Hub**: Dedicated **FasterMP** tab with a live server browser (`fastermp.app`), 1-click direct boot into servers, an **RP Character Notes** tab (create, edit, pin, and search character bios/facts), one-click FasterMP DLL install/update/remove, stray DLL scanner & mover, host log diagnostics, and live client settings (display name, UI scale, favorites, and history).
- **Per-Launcher Release Updater & Markdown Patch Notes**: Configure a GitHub or Gitea/Forgejo release link (such as VODKA or Larp More Better) on any compatibility layer to check for new releases, read cleanly formatted Markdown patch notes, and extract updated release ZIPs directly over the launcher folder—with an info tooltip explaining ZIP-over-folder updates, smart launcher-matching ZIP selection, and pre-extract executable verification.
- **Direct Play (`Play ▶`) & Per-Launcher Options Menu (`Options ▾`)**: Launch directly from launcher cards without opening the runner GUI first, plus a per-launcher **Options ▾** dropdown for **Open launcher UI**, **Clear shader cache**, **Clear runner logs**, quick folder shortcuts (launcher, shader cache, mods, saves), and **Check for updates**.
- **EXE Mod Installer Tracking & Smarter Discovery**: Support importing and running `.exe` mod installers with before/after mods-folder snapshots, automatic mod identification and local version detection, and improved launcher/mod discovery.
- **Timeline Hover Scrubbing**: Hover-scrub video clips directly on the timeline with live preview monitor seeking.

## 1.3.0

- **NLE Timeline Workspace & Resizable Panels**: Reorganized the Projects & Timeline editor into a 2-column upper split (**Project Bin** | **Timeline Preview**), a dedicated middle toolbar strip (**Overlay Options / Editing Tools / Export**), and a full-width **Editing Timeline** below—with draggable horizontal and vertical panel splitters (double-click to reset, saved across reloads) and container-scaled video preview.
- **Grey Glass & White Glass Panel Surfaces**: Replaced the blue timeline panel backgrounds with translucent frosted glass and added a top-bar **Grey Glass | White Glass** toggle plus a live **Opacity** slider (`5%`–`90%`) with automatic dark/light contrast.
- **Live Draggable & Resizable FPS + Frametime Overlay**: Preview, drag, and resize the benchmark-style FPS overlay directly on the timeline video and burn it at your exact custom position and scale on export. Displays large bold white **Base FPS**, smaller muted **Frame Gen FPS** with an `FG` badge when frame generation is active, and a flicker-free scrolling frametime graph with a coral dashed `33.3 ms` reference line (20 Hz CapFrameX telemetry, 60 FPS canvas preview, 10 Hz centisecond-aligned `.ass` export).
- **Per-Clip Audio Effects (`✦ Clip effects`)**: Added a **Clip effects** button on every `V1` video clip with a per-clip **Volume** slider (`0%–200%`) plus **Audio Fade In** and **Audio Fade Out** toggles and duration sliders (`0.1s–5.0s`), applied live during playback and in ffmpeg MP4 exports.
- **Timeline Media Overlays (`OV1`) & Clip Pinning**: Layer PNGs/images from the Project Bin onto Track `OV1` with timeline sliding, edge-handle duration resizing, video-monitor drag & resize, Appear/Disappear animations (`fade`, `slide-left/right/up/down`, `pop`), and **Pin to clip underneath** so inserting or reordering `V1` clips keeps pinned overlays locked to their clip.
- **Smart Project Bin Drag & Drop**: Drag images from the Project Bin onto the timeline to auto-place on `OV1` at the drop time, drag audio clips to `A1`, and drag video clips onto `V1` with a live left/right/between-clips insertion indicator.
- **Image Edit / Screenshot Studio (`EXPERIMENTAL`)**: New subtab in **Recordings** to capture frames from project clips (or via **📸 Grab Frame** on the timeline), layer Project Bin PNGs, text, badges, arrows, and shapes on a `1920×1080` canvas with background filters, and save directly to the Project Bin or `thumbnails/`.
- **YouTube-Style Recordings Grid & Watch Stage**: Recordings now display cached 16:9 video thumbnails (`/thumb/<id>`) in a responsive multi-column grid with compact FPS strips and a full-width Watch Stage when playing or trimming a clip.
- **Tactile UI Animations & Effects**: Added smooth page/drawer transitions, spring toasts and modals, tactile button press & click ripples, and cursor-following specular sheen on cards.
- **Persistent Export Progress Dock & Timeline Alignment Fix**: Added a floating bottom-right export progress card visible across all tabs, and unified coordinate mapping (`0%–100%`) across the ruler, `V1`, `A1`, `OV1`, `FPS Data`, and playhead.

## 1.2.0

- **Standalone installation (no Python required)**: `Install.cmd` / `install.ps1` now automatically bundles an embedded Python runtime when Python 3.12+ is not installed, and `Build Standalone.ps1` + `Vicehub.iss` build self-contained portable ZIP and Inno Setup installers.
- **Native folder & file browse buttons**: Pick launcher executables, save folders, mod folders, search folders, recordings library folders, and timeline audio files with native Windows dialogs instead of pasting paths.
- **Default Glass theme & artwork**: Fresh installations now start with the Glass theme (100% clarity) and bundled wallpaper artwork.
- **Timeline Editor v2**: Added `A1` audio track support (import audio clips, offset, trim, volume, mute, synced playback & ffmpeg audio mix), clip transitions (`Crossfade`, `Dip to black`, `Wipe left`, `Wipe right`), `Split / Razor` tool (`S` shortcut), and optional burned-in FPS HUD overlays on MP4 export.
- **Mod Library & Named Project Folders**: Installed mods now appear above Existing ASI installations, unified Check for updates + Update all covers both GitHub and Browse Mods links, 1-click Install from GitHub on Browse Mods detail pages, and named project folders with sliced CapFrameX FPS telemetry.

## 1.1.0

- Vicehub can update itself. It checks for a new version when you open it, and you choose when to install it.
- Add mods from GitHub, check them for newer releases, and update them in every compatibility layer.

## 1.0.0

- First public version.

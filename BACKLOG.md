# Vicehub Feature Backlog

## Completed (Implemented in v2.3.0 Working Tree)

### 1. Mod Profiles & Conflict Control
- [x] **One-Click Mod Loadouts (Profiles):** Capture, rename, delete, preview, and switch complete mod sets with automatic stashing and restoration of locally edited mod configs (`mod_profiles.py`, `browse.js`).
- [x] **File-Level Conflict Inspector & Override-Aware Installs:** Detect overlapping target files across mods, allow intentional overrides during install, and pick active winners per file with persistent load order (`mod_profiles.py`, `mod_manager.py`, `browse.js`).
- [x] **Inline Mod Config Editor:** Inspect, edit, syntax-validate, save (with tracked hash updates), and reset mod `.ini`/`.toml`/`.json`/`.cfg` files directly in Mod Details (`mod_profiles.py`, `browse.js`).

### 2. Diagnostics & Crash Recovery
- [x] **Automatic Crash Drawer:** Auto-inspect short/abnormal exits (`< 25s`) or run on-demand inspection of `ViceHook.log`, `VISE.log`, launcher logs, `.dmp` dumps, and Windows Application Error Event Viewer entries with one-click **Copy Diagnostic Report** (`diagnostics.py`, `diagnostics.js`).
- [x] **Launch in Safe Mode (No Mods):** Temporarily stash installed mods before launching any profile and automatically restore them on game exit (or manually via the Home banner) (`diagnostics.py`, `server.py`, `index.html`).
- [x] **System Health Check ("Doctor"):** One-click health audit checking Python, `ffmpeg`, Safe Mode state, launcher executables, ViceHook/VISE conflicts, config syntax, drive free space, active file conflicts, and running game processes (`diagnostics.py`, `diagnostics.js`).

### 3. Performance & Playtime Tracking
- [x] **Playtime & Session History:** Automatically log session duration, total playtime, and last-played timestamps per launcher via the process monitor, displayed on Home cards and in Tools & Health (`playtime.py`, `server.py`, `index.html`, `diagnostics.js`).
- [x] **Side-by-Side Benchmark Compare:** Compare 2–4 CapFrameX runs against a chosen baseline with Avg FPS, 1% Low, 0.1% Low, and delta columns (`playtime.py`, `diagnostics.js`).

### 4. Save Vault Depth
- [x] **Rolling Version History per Slot:** Automatically archive the last 5 revisions per auto-grabbed save slot into `data/saves/history/` with one-click **Restore Revision** (`save_manager.py`, `saves.js`).
- [x] **Save Tags, Notes & Pinning:** Pin favorite vault snapshots to the top, attach freeform notes and comma-separated tags, and filter by tag (`save_manager.py`, `saves.js`).

### 5. Native Desktop & UX Polish
- [x] **Hub Backup & Restore Wizard:** Selective `.zip` export and restore for Hub config (`workspace-v2.json`), saves, mod library, mod loadouts, presets, and custom artwork, with automatic pre-restore safety snapshots (`backup_manager.py`, `diagnostics.js`).
- [x] **Global Command Palette (`Ctrl+K`):** Instant search across launchers, Safe Mode launches, mod loadouts, pages, tools, and mods (`command_palette.js`, `index.html`).
- [x] **Gamepad / Controller Navigation:** Native WebView2 Gamepad API navigation (D-pad/Left Stick selection, A=Play, X=Safe Mode, Y=Search, B=Close) (`command_palette.js`).
- [x] **Windows System Tray & Minimize-to-Tray:** Native `NotifyIcon` with context menu (`Show Vicehub`, `Minimize to Tray`, `Exit Vicehub`), double-click restore, optional minimize-on-launch, and automatic restore on game exit (`Desktop.cs`, `index.html`, `diagnostics.js`).

---

## Completed (Implemented in v2.4 Working Tree)
- [x] **Smart Dependency Checks (`mod_manager.py`, `browse.js`, `server.py`):** Detect required frameworks and addons (`ViceHook`, `VISE`, `ViceLuau`, `ViceLua`, `vi_radio`) before installing a mod, flag missing prerequisites inside the Install modal, and offer one-click installation from the local Mod Library or GitHub.
- [x] **Launcher Update Changelog, File-Diff Preview & Rollback (`launcher_updates.py`, `launcher_updates.js`, `server.py`):** Preview upstream release notes and exact overwritten/new/protected files (highlighting touched configs) before updating, automatically save a rollback snapshot of overwritten files before applying updates (up to 3 per launcher), and restore in one click from Patch Notes or `Options ▾`.
- [x] **Shader Cache Cleaner & Storage Manager in Doctor (`diagnostics.py`, `diagnostics.js`, `server.py`):** Scan and safely clear NVIDIA, Windows DirectX (`D3DSCache`), AMD, and per-launcher shader caches plus inspect Vicehub storage usage (`backups`, `launcher-rollbacks`, `staging`, `thumbs`, `packages`, `saves`, `recordings`) with one-click cleanup for safe buckets.
- [x] **Optional GitHub Token in Settings (`mod_manager.py`, `launcher_updates.py`, `fastermp.py`, `settings.js`, `server.py`):** Configure an optional local GitHub Personal Access Token under **Settings → Hub & API** (stored in `data/github-token.txt`, excluded from Hub Backup ZIPs, stripped on cross-host redirects) with live rate-limit inspection to raise GitHub API quota from 60 to 5,000 req/hr.

## Future Ideas (Post-v2.4)
- **Save Snapshot Screenshot Thumbnails:** Optionally attach or auto-capture a frame thumbnail alongside vault snapshots.
- **Tray Quick-Launch Submenu:** Populate favorite launchers and Force Stop directly in the Windows tray right-click menu.

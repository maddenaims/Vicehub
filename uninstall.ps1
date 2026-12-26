<#
Removes Vicehub. Your saves, mod packages, presets and settings in the data folder are kept
unless you add -RemoveData. Launchers, games and recordings are never touched.
#>
param([switch]$RemoveData)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not (Test-Path (Join-Path $root 'python-path.txt')) -and -not (Test-Path (Join-Path $root 'python\python.exe'))) { throw 'This folder is not an installed copy of Vicehub.' }
if (Get-Process Vicehub -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $root 'Vicehub.exe') }) { throw 'Close Vicehub first.' }
foreach ($folder in 'Programs', 'Desktop') {
    $link = Join-Path ([Environment]::GetFolderPath($folder)) 'Vicehub.lnk'
    if ((Test-Path $link) -and (New-Object -ComObject WScript.Shell).CreateShortcut($link).TargetPath -eq (Join-Path $root 'Vicehub.exe')) { Remove-Item $link }
}
$names = 'server.py', 'guard.py', 'recorder.py', 'share.py', 'share_worker.py', 'app_update.py', 'VERSION', 'CHANGELOG.md', 'update.js', 'settings_manager.py', 'mod_manager.py', 'mod_profiles.py', 'mod_switches.py', 'repair.py', 'diagnostics.py', 'playtime.py', 'backup_manager.py', 'image_inpaint.py', 'github_mods.py', 'save_manager.py', 'session_sync.py', 'recordings.py', 'clips.py', 'projects.py', 'customize.py', 'site_browser.py', 'discovery.py', 'fastermp.py', 'launcher_updates.py', 'launcher_installer.py',
    'index.html', 'settings.js', 'browse.js', 'switches.js', 'github.js', 'saves.js', 'recordings.js', 'timeline.js', 'image_editor.js', 'customize.js', 'fastermp.js', 'launcher_updates.js', 'diagnostics.js', 'guard.js', 'share.js', 'command_palette.js',
    'Desktop.cs', 'Vicehub.ico', 'Vicehub.exe', 'Vicehub.exe.config', 'Build Desktop.ps1', 'Start Vicehub.cmd', 'README.md', 'MOD-LOADOUTS.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md',
    'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.WinForms.dll', 'WebView2Loader.dll', 'desktop-error.log', 'desktop-server-error.log', 'python-path.txt',
    'webview2', 'fonts', 'default-art', 'python', '__pycache__', 'uninstall.ps1'
if ($RemoveData) { $names += 'data' }
foreach ($name in $names) {
    $path = Join-Path $root $name
    if (Test-Path $path) { Remove-Item $path -Recurse -Force }
}
if ($RemoveData) { Write-Host 'Vicehub and its data were removed.' } else { Write-Host "Vicehub was removed. Your data is still in $root\data" }

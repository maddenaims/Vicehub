<#
Installs or updates Vicehub for the current user. No administrator rights needed.

  .\install.ps1                                  install to %LOCALAPPDATA%\Programs\Vicehub
  .\install.ps1 -InstallDir "D:\Apps\Vicehub"    install somewhere else
  .\install.ps1 -DesktopShortcut                 also add a desktop shortcut
  .\install.ps1 -NoShortcuts -NoLaunch           copy and build only

Running it again updates the app and keeps the data folder.
#>
param(
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\Vicehub'),
    [switch]$DesktopShortcut,
    [switch]$NoShortcuts,
    [switch]$NoLaunch
)
$ErrorActionPreference = 'Stop'

function Find-HubPython {
    $candidates = @()
    foreach ($root in "$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles) {
        if (Test-Path $root) {
            $candidates += Get-ChildItem $root -Directory -Filter 'Python3*' |
                Sort-Object { [int]($_.Name -replace '\D', '') } -Descending | ForEach-Object { Join-Path $_.FullName 'python.exe' }
        }
    }
    $onPath = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($onPath) { $candidates += $onPath.Source }
    foreach ($exe in $candidates) {
        # The WindowsApps python.exe can be a stub that only opens the Microsoft Store, so ask it.
        if (-not (Test-Path $exe)) { continue }
        try {
            $real = & $exe -c "import sys; print(sys.executable if sys.version_info >= (3, 12) else '')"
            if ($LASTEXITCODE -eq 0 -and $real) { return "$real".Trim() }
        } catch { }
    }
}

function Test-WebView2 {
    $id = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    foreach ($key in "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$id", "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$id", "HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$id") {
        $found = Get-ItemProperty $key -Name pv -ErrorAction SilentlyContinue
        if ($found -and $found.pv -and $found.pv -ne '0.0.0.0') { return $true }
    }
    return $false
}

function Install-WithWinget([string]$Id, [string]$Label, [string]$Url) {
    if (Get-Command winget.exe -ErrorAction SilentlyContinue) {
        if ((Read-Host "$Label is required. Install it now with winget? [y/N]") -match '^(y|yes)$') {
            winget install --id $Id --exact --source winget | Out-Host
            return
        }
    }
    throw "$Label is required. Install it from $Url, then run Install.cmd again."
}

function New-Shortcut([string]$Folder, [string]$Target) {
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $Folder 'Vicehub.lnk'))
    $link.TargetPath = $Target
    $link.WorkingDirectory = Split-Path $Target
    $link.Save()
}

try {
    $source = $PSScriptRoot
    $InstallDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($InstallDir).TrimEnd('\')
    if ($InstallDir -match '^[A-Za-z]:$') { throw 'Choose a folder on the drive, not the drive itself.' }

    $python = Find-HubPython
    if (-not $python) {
        Install-WithWinget 'Python.Python.3.13' 'Python 3.12 or newer' 'https://www.python.org/downloads/windows/'
        $python = Find-HubPython
        if (-not $python) { throw 'Python was installed but could not be found. Run Install.cmd again.' }
    }
    Write-Host "Python: $python"
    if (-not (Test-WebView2)) {
        Install-WithWinget 'Microsoft.EdgeWebView2Runtime' 'Microsoft Edge WebView2 Runtime' 'https://developer.microsoft.com/microsoft-edge/webview2/'
    }

    $running = Get-Process Vicehub -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $InstallDir 'Vicehub.exe') }
    if ($running) { throw 'Vicehub is open. Close it, then run Install.cmd again.' }

    New-Item -ItemType Directory -Force $InstallDir | Out-Null
    if ($InstallDir -ne $source) {
        $files = 'server.py', 'settings_manager.py', 'mod_manager.py', 'github_mods.py', 'save_manager.py', 'recordings.py', 'clips.py', 'customize.py', 'site_browser.py', 'discovery.py',
            'index.html', 'settings.js', 'browse.js', 'github.js', 'saves.js', 'recordings.js', 'customize.js',
            'Desktop.cs', 'Vicehub.ico', 'Vicehub.exe.config', 'Build Desktop.ps1', 'Start Vicehub.cmd', 'uninstall.ps1', 'README.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md'
        foreach ($name in $files) {
            $from = Join-Path $source $name
            if (Test-Path $from) { Copy-Item $from $InstallDir -Force }
            elseif ($name -notin 'README.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md') { throw "$name is missing. Download Vicehub again and extract the whole ZIP." }
        }
        foreach ($folder in 'webview2', 'fonts') { Copy-Item (Join-Path $source $folder) $InstallDir -Recurse -Force }
    }
    # Files from a downloaded ZIP are marked as blocked, which stops .NET from loading the DLLs.
    Get-ChildItem $InstallDir -File | Unblock-File
    Get-ChildItem (Join-Path $InstallDir 'webview2') -File | Unblock-File
    & (Join-Path $InstallDir 'Build Desktop.ps1')
    [IO.File]::WriteAllText((Join-Path $InstallDir 'python-path.txt'), $python)

    $app = Join-Path $InstallDir 'Vicehub.exe'
    if (-not $NoShortcuts) {
        New-Shortcut ([Environment]::GetFolderPath('Programs')) $app
        if ($DesktopShortcut) { New-Shortcut ([Environment]::GetFolderPath('Desktop')) $app }
    }
    Write-Host "Vicehub is installed in $InstallDir" -ForegroundColor Green
    if (-not $NoLaunch) { Start-Process $app }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}

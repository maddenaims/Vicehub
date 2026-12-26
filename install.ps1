<#
Installs or updates Vicehub for the current user. No administrator rights or Python needed.

  .\install.ps1                                  install to %LOCALAPPDATA%\Programs\Vicehub
  .\install.ps1 -InstallDir "D:\Apps\Vicehub"    install somewhere else
  .\install.ps1 -Standalone                      bundle embedded Python inside Vicehub (no system Python required)
  .\install.ps1 -DesktopShortcut                 also add a desktop shortcut
  .\install.ps1 -NoShortcuts -NoLaunch           copy and build only

The app runs it with -Update and -WaitFor to update itself.

Running it again updates the app and keeps the data folder.
#>
param(
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\Vicehub'),
    [switch]$Standalone,
    [switch]$DesktopShortcut,
    [switch]$NoShortcuts,
    [switch]$NoLaunch,
    [switch]$Update,
    [int]$WaitFor
)
$ErrorActionPreference = 'Stop'
$EmbedPythonUrl = 'https://www.python.org/ftp/python/3.13.3/python-3.13.3-embed-amd64.zip'

function Find-HubPython([string]$TargetDir) {
    $bundled = Join-Path $TargetDir 'python\python.exe'
    if (Test-Path $bundled) { return $bundled }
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

function Install-EmbeddedPython([string]$TargetDir) {
    $pyDir = Join-Path $TargetDir 'python'
    $pyExe = Join-Path $pyDir 'python.exe'
    if (Test-Path $pyExe) { return $pyExe }
    Write-Host 'Downloading standalone Python runtime (no system Python needed)...'
    $zip = Join-Path ([IO.Path]::GetTempPath()) ('vicehub-py-' + [Guid]::NewGuid().ToString('N') + '.zip')
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $EmbedPythonUrl -OutFile $zip -UseBasicParsing
        New-Item -ItemType Directory -Force $pyDir | Out-Null
        Expand-Archive -Path $zip -DestinationPath $pyDir -Force
        # Allow importing Vicehub modules from the parent folder.
        $pth = Get-ChildItem $pyDir -Filter 'python*._pth' | Select-Object -First 1
        if ($pth) {
            $lines = Get-Content $pth.FullName
            if ($lines -notcontains '..') { $lines += '..' }
            $lines = $lines -replace '^#\s*import site', 'import site'
            [IO.File]::WriteAllLines($pth.FullName, $lines)
        }
        if (-not (Test-Path $pyExe)) { throw 'Embedded Python download did not contain python.exe.' }
        return $pyExe
    } finally {
        if (Test-Path $zip) { Remove-Item $zip -Force -ErrorAction SilentlyContinue }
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
    if (-not $Update -and (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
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

function Get-OpenApp { Get-Process Vicehub -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $InstallDir 'Vicehub.exe') } }

function Write-Result([bool]$Ok, [string]$Message) {
    $version = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'VERSION')).Trim()
    $json = @{ ok = $Ok; version = $version; error = $Message } | ConvertTo-Json
    [IO.File]::WriteAllText((Join-Path $InstallDir 'data\app-update-result.json'), $json)
}

$undo = $null
try {
    $source = $PSScriptRoot
    $InstallDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($InstallDir).TrimEnd('\')
    if ($InstallDir -match '^[A-Za-z]:$') { throw 'Choose a folder on the drive, not the drive itself.' }

    if ($Update) {
        # The app closes itself after starting this script. Wait for its window and its service.
        $deadline = (Get-Date).AddSeconds(60)
        while (((Get-OpenApp) -or ($WaitFor -and (Get-Process -Id $WaitFor -ErrorAction SilentlyContinue))) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500 }
    }
    if (Get-OpenApp) { throw 'Vicehub is open. Close it, then run Install.cmd again.' }

    New-Item -ItemType Directory -Force $InstallDir | Out-Null
    foreach ($sub in 'data', 'data\mods', 'data\saves', 'data\packages') {
        New-Item -ItemType Directory -Force (Join-Path $InstallDir $sub) | Out-Null
    }

    $python = if ($Standalone) { Install-EmbeddedPython $InstallDir } else { Find-HubPython $InstallDir }
    if (-not $python) {
        $python = Install-EmbeddedPython $InstallDir
    }
    Write-Host "Python: $python"
    if (-not (Test-WebView2)) {
        Install-WithWinget 'Microsoft.EdgeWebView2Runtime' 'Microsoft Edge WebView2 Runtime' 'https://developer.microsoft.com/microsoft-edge/webview2/'
    }

    if ($InstallDir -ne $source) {
        $files = 'server.py', 'guard.py', 'recorder.py', 'share.py', 'share_worker.py', 'app_update.py', 'VERSION', 'update.js', 'settings_manager.py', 'mod_manager.py', 'mod_profiles.py', 'mod_switches.py', 'repair.py', 'diagnostics.py', 'playtime.py', 'backup_manager.py', 'image_inpaint.py', 'github_mods.py', 'save_manager.py', 'session_sync.py', 'recordings.py', 'clips.py', 'projects.py', 'customize.py', 'site_browser.py', 'discovery.py', 'fastermp.py', 'launcher_updates.py', 'launcher_installer.py',
            'index.html', 'settings.js', 'browse.js', 'switches.js', 'github.js', 'saves.js', 'recordings.js', 'timeline.js', 'image_editor.js', 'customize.js', 'fastermp.js', 'launcher_updates.js', 'diagnostics.js', 'guard.js', 'share.js', 'command_palette.js',
            'Desktop.cs', 'SiteDownload.cs', 'Vicehub.ico', 'Vicehub.exe.config', 'Build Desktop.ps1', 'Start Vicehub.cmd', 'uninstall.ps1', 'README.md', 'MOD-LOADOUTS.md', 'CHANGELOG.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md'
        if (Test-Path (Join-Path $InstallDir 'server.py')) {
            # Keep the current app files until the new version is in place. Data, python, and anything else in the folder is not touched.
            $undo = Join-Path ([IO.Path]::GetTempPath()) ('Vicehub-undo-' + [Guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory $undo | Out-Null
            $appFiles = $files + 'webview2', 'fonts', 'default-art', 'Vicehub.exe', 'SiteDownload.exe', 'python-path.txt', 'WebView2Loader.dll', 'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.WinForms.dll'
            Get-ChildItem $InstallDir -Force | Where-Object { $_.Name -in $appFiles } | Copy-Item -Destination $undo -Recurse -Force
        }
        foreach ($name in $files) {
            $from = Join-Path $source $name
            if (Test-Path $from) { Copy-Item $from $InstallDir -Force }
            elseif ($name -notin 'README.md', 'MOD-LOADOUTS.md', 'CHANGELOG.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md') { throw "$name is missing. Download Vicehub again and extract the whole ZIP." }
        }
        foreach ($folder in 'webview2', 'fonts', 'default-art') {
            $srcDir = Join-Path $source $folder
            if (Test-Path $srcDir) { Copy-Item $srcDir $InstallDir -Recurse -Force }
        }
    }
    # Files from a downloaded ZIP are marked as blocked, which stops .NET from loading the DLLs.
    Get-ChildItem $InstallDir -File | Unblock-File
    Get-ChildItem (Join-Path $InstallDir 'webview2') -File | Unblock-File
    & (Join-Path $InstallDir 'Build Desktop.ps1')
    # Make sure the new version loads before relying on it.
    & $python -c "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import ast, pathlib; [ast.parse(f.read_text(encoding='utf-8')) for f in pathlib.Path(sys.argv[1]).glob('*.py')]" $InstallDir
    if ($LASTEXITCODE -ne 0) { throw 'The new version does not work with the installed Python.' }
    [IO.File]::WriteAllText((Join-Path $InstallDir 'python-path.txt'), $python)

    $app = Join-Path $InstallDir 'Vicehub.exe'
    if (-not $NoShortcuts -and -not $Update) {
        New-Shortcut ([Environment]::GetFolderPath('Programs')) $app
        if ($DesktopShortcut) { New-Shortcut ([Environment]::GetFolderPath('Desktop')) $app }
    }
    Write-Host "Vicehub is installed in $InstallDir" -ForegroundColor Green
    if ($Update) { Write-Result $true '' }
    if ($undo) { Remove-Item $undo -Recurse -Force -ErrorAction SilentlyContinue }
    if (-not $NoLaunch) { Start-Process $app -WorkingDirectory $InstallDir }
} catch {
    $message = $_.Exception.Message
    Write-Host $message -ForegroundColor Red
    if ($undo) {
        try {
            Get-ChildItem $undo -Force | Copy-Item -Destination $InstallDir -Recurse -Force
            Remove-Item $undo -Recurse -Force -ErrorAction SilentlyContinue
            Write-Host 'Your previous version was restored.'
        } catch { $message += " Your previous version could not be restored; its files are in $undo" }
    }
    if ($Update) {
        Write-Result $false $message
        $app = Join-Path $InstallDir 'Vicehub.exe'
        if (-not $NoLaunch -and (Test-Path $app) -and -not (Get-OpenApp)) { Start-Process $app -WorkingDirectory $InstallDir }
    }
    exit 1
}

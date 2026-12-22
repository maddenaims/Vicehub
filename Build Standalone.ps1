<#
Builds a self-contained standalone Windows distribution of Vicehub (no Python required).
Output:
  dist\Vicehub-Standalone-<version>\        Ready-to-run portable folder (double-click Vicehub.exe)
  dist\Vicehub-Standalone-<version>.zip     Portable ZIP archive
  dist\Vicehub-Setup-<version>.exe          Windows installer (if Inno Setup iscc.exe is installed)
#>
param(
    [string]$OutDir = (Join-Path $PSScriptRoot 'dist')
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$version = [IO.File]::ReadAllText((Join-Path $root 'VERSION')).Trim()
$stage = Join-Path $OutDir "Vicehub-Standalone-$version"
$zipOut = Join-Path $OutDir "Vicehub-Standalone-$version.zip"

if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null

# Run install.ps1 in standalone mode into the staging folder (bundles embedded Python + builds Vicehub.exe)
& (Join-Path $root 'install.ps1') -InstallDir $stage -Standalone -NoShortcuts -NoLaunch

# Use a portable relative marker so Vicehub.exe always uses its bundled .\python\python.exe
Remove-Item (Join-Path $stage 'python-path.txt') -Force -ErrorAction SilentlyContinue

if (Test-Path $zipOut) { Remove-Item $zipOut -Force }
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zipOut -CompressionLevel Optimal
Write-Host "Built standalone portable ZIP: $zipOut" -ForegroundColor Green

$iscc = Get-Command iscc.exe -ErrorAction SilentlyContinue
if (-not $iscc) {
    foreach ($p in "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") {
        if (Test-Path $p) { $iscc = Get-Item $p; break }
    }
}
if ($iscc) {
    & $iscc.FullName "/DMyAppVersion=$version" "/DStageDir=$stage" "/DOutDir=$OutDir" (Join-Path $root 'Vicehub.iss')
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup build failed.' }
    Write-Host "Built Windows installer in $OutDir" -ForegroundColor Green
} else {
    Write-Host 'Inno Setup (ISCC.exe) not installed — skipped .exe installer; Vicehub.iss is ready when Inno Setup is available.'
}

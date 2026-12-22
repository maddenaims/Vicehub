# Compiles Desktop.cs into Vicehub.exe with the C# compiler included in Windows.
$ErrorActionPreference = 'Stop'
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { throw '.NET Framework 4.8 is required. It is included in Windows 10 and 11; turn it on under Windows Features.' }
Push-Location $PSScriptRoot
try {
    foreach ($dll in 'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.WinForms.dll', 'WebView2Loader.dll') {
        Copy-Item (Join-Path 'webview2' $dll) $dll -Force
        Unblock-File $dll
    }
    & $csc /nologo /target:winexe /platform:x64 /out:Vicehub.exe /main:Program /win32icon:Vicehub.ico /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.Extensions.dll /reference:Microsoft.Web.WebView2.Core.dll /reference:Microsoft.Web.WebView2.WinForms.dll Desktop.cs SiteDownload.cs
    if ($LASTEXITCODE -ne 0) { throw 'Desktop build failed. Close Vicehub before rebuilding.' }
    & $csc /nologo /target:winexe /platform:x64 /out:SiteDownload.exe /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:Microsoft.Web.WebView2.Core.dll /reference:Microsoft.Web.WebView2.WinForms.dll /reference:System.Web.Extensions.dll SiteDownload.cs
    if ($LASTEXITCODE -ne 0) { throw 'Site download helper build failed.' }
} finally {
    Pop-Location
}

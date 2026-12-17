param(
    [Parameter(Mandatory)]
    [string] $MakeAppx,
    [string] $Python = 'python',
    [string] $IdentityName,
    [string] $Publisher,
    [string] $PublisherDisplayName
)

$ErrorActionPreference = 'Stop'
$project = Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')
$makeAppxPath = (Resolve-Path -LiteralPath $MakeAppx).Path
$signature = Get-AuthenticodeSignature -LiteralPath $makeAppxPath
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
    throw 'MakeAppx must have a valid Microsoft signature.'
}
Push-Location $project
try {
    $appVersion = & $Python -c 'from wallpaper_atlas import __version__; print(__version__)' | Out-String
    if ($LASTEXITCODE -ne 0) { throw 'Could not read the Atlas of Images version.' }
    $appVersion = $appVersion.Trim()
    if ($appVersion -cnotmatch '^(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})$' -or
        ($appVersion.Split('.') | Where-Object { [int] $_ -gt 65535 })) {
        throw 'Atlas of Images must use an X.Y.Z version with numeric components from 0 to 65535.'
    }

    if ($IdentityName -or $Publisher -or $PublisherDisplayName) {
        if (!$IdentityName -or !$Publisher -or !$PublisherDisplayName) { throw 'Incomplete Store identity.' }
    }
    & $Python -c "from wallpaper_atlas import collection as c; c.refresh(c.BUNDLED.parent, None); print('Verified catalog records:', len(c.read(c.BUNDLED)['records']))"
    if ($LASTEXITCODE) { throw 'Could not verify the public catalog.' }

    $build = New-Item -ItemType Directory -Force -Path 'build\windows'
    $dist = New-Item -ItemType Directory -Force -Path 'dist'
    $env:ATLAS_BUILD_ICON = Join-Path $build.FullName 'AtlasOfImages.ico'
    @'
import os
from wallpaper_atlas.branding import icon_image
icon_image(256).save(os.environ["ATLAS_BUILD_ICON"], sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
'@ | & $Python -
    if ($LASTEXITCODE -ne 0) { throw 'Could not generate the application icon.' }

    $stage = New-Item -ItemType Directory -Path (Join-Path $build.FullName ([guid]::NewGuid().ToString('N')))
    $versionFile = Join-Path $stage.FullName 'version.txt'
    $numbers = $appVersion.Replace('.', ', ') + ', 0'
    @"
VSVersionInfo(
    ffi=FixedFileInfo(filevers=($numbers), prodvers=($numbers), fileType=1),
    kids=[
        StringFileInfo([StringTable('040904B0', [
            StringStruct('FileDescription', 'Atlas of Images'),
            StringStruct('ProductName', 'Atlas of Images'),
            StringStruct('FileVersion', '$appVersion.0'),
            StringStruct('ProductVersion', '$appVersion')
        ])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])
    ]
)
"@ | Set-Content -LiteralPath $versionFile -Encoding ASCII
    $arguments = @(
        '--noconfirm', '--onedir', '--windowed', '--log-level', 'WARN', '--name', 'AtlasOfImages',
        '--workpath', $build.FullName, '--distpath', $stage.FullName, '--specpath', $build.FullName,
        '--version-file', $versionFile, '--icon', $env:ATLAS_BUILD_ICON, '--hidden-import', 'pystray._win32',
        '--collect-data', 'wallpaper_atlas', 'windows_entry.py'
    )
    & $Python -m PyInstaller @arguments
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }

    $layout = Join-Path $stage.FullName 'AtlasOfImages'
    $runtime = Join-Path $layout '_internal'
    $assets = New-Item -ItemType Directory -Force -Path (Join-Path $runtime 'wallpaper_atlas/assets/gallery')
    foreach ($asset in 'atlas.js','native.js','labels.js','atlas.css','index.html') {
        Copy-Item -LiteralPath "docs/design/prototype/$asset" -Destination $assets.FullName
    }
    $sdk = Join-Path $stage.FullName 'WebView2.zip'
    $version = '1.0.4402.50'
    Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$version/microsoft.web.webview2.$version.nupkg" -OutFile $sdk
    if ((Get-FileHash $sdk -Algorithm SHA256).Hash -ne 'ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b') {
        throw 'Unexpected WebView2 SDK digest.'
    }
    $unpacked = Join-Path $stage.FullName 'WebView2'
    Expand-Archive -LiteralPath $sdk -DestinationPath $unpacked
    foreach ($dll in 'Core','WinForms') {
        Copy-Item "$unpacked/lib/net462/Microsoft.Web.WebView2.$dll.dll" -Destination $runtime
    }
    Copy-Item "$unpacked/runtimes/win-x64/native/WebView2Loader.dll" -Destination $runtime
    foreach ($name in 'LICENSE','NOTICE') {
        Copy-Item "$unpacked/$name.txt" -Destination "$layout/WebView2-$name.txt"
    }
    if ($IdentityName -and !(Test-Path (Join-Path $layout '_internal/wallpaper_atlas/assets/collection.json'))) {
        throw 'The Store layout is missing its catalog.'
    }
    Copy-Item -LiteralPath (Join-Path $layout 'AtlasOfImages.exe') -Destination (Join-Path $layout 'AtlasOfImagesStartup.exe')
    Copy-Item -LiteralPath 'LICENSE' -Destination (Join-Path $layout 'LICENSE')
    [xml] $manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'AppxManifest.xml') -Raw
    $manifest.Package.Identity.SetAttribute('Version', "$appVersion.0")
    if ($IdentityName) { $manifest.Package.Identity.Name = $IdentityName }
    if ($Publisher) { $manifest.Package.Identity.Publisher = $Publisher }
    if ($PublisherDisplayName) { $manifest.Package.Properties.PublisherDisplayName = $PublisherDisplayName }
    $manifest.Save((Join-Path $layout 'AppxManifest.xml'))
    $env:ATLAS_BUILD_ASSETS = (New-Item -ItemType Directory -Path (Join-Path $layout 'Assets')).FullName
    @'
import os
from pathlib import Path
from wallpaper_atlas.branding import icon_image
assets = Path(os.environ["ATLAS_BUILD_ASSETS"])
for size, name in [(50, "StoreLogo"), (150, "Square150x150Logo"), (44, "Square44x44Logo")]:
    icon_image(size).save(assets / f"{name}.png")
'@ | & $Python -
    if ($LASTEXITCODE -ne 0) { throw 'Could not create MSIX assets.' }

    $buildType = if ($IdentityName -and $Publisher) { 'store' } else { 'preview' }
    $output = Join-Path $dist.FullName "AtlasOfImages-$buildType-x64.msix"
    & $makeAppxPath pack /d $layout /p $output /o | Select-Object -Last 8
    if ($LASTEXITCODE -ne 0) { throw 'MSIX packaging failed.' }
    Get-Item -LiteralPath $output
} finally {
    Remove-Item Env:ATLAS_BUILD_ICON,Env:ATLAS_BUILD_ASSETS -ErrorAction SilentlyContinue
    Pop-Location
}

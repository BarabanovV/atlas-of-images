# Isolated GitHub-hosted VM only. Never sign the Store artifact or export a key.
$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows') {
    throw 'Disposable Windows runner required'
}
$name = 'WallpaperAtlas.Preview'
if ((Get-AppxPackage -Name $name) -or (Test-Path "$env:LOCALAPPDATA\WallpaperAtlas\atlas.sqlite3")) {
    throw 'Expected a clean profile'
}
$file = Join-Path $env:RUNNER_TEMP 'startup-test.msix'
Copy-Item -LiteralPath 'dist\AtlasOfImages-preview-x64.msix' -Destination $file
$sign = Get-Item "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" |
    Sort-Object { [version]$_.Directory.Parent.Name } -Descending | Select-Object -First 1
if (!$sign) { throw 'SignTool missing' }
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=Wallpaper Atlas Preview' `
    -CertStoreLocation Cert:\CurrentUser\My -KeyExportPolicy NonExportable -NotAfter (Get-Date).AddDays(1)
try {
    & $sign.FullName sign /fd SHA256 /sha1 $cert.Thumbprint $file
    if ($LASTEXITCODE) { throw 'Preview signing failed' }
    $public = Export-Certificate -Cert $cert -FilePath "$file.cer"
    $trusted = Import-Certificate -FilePath $public.FullName -CertStoreLocation Cert:\LocalMachine\TrustedPeople
    Add-AppxPackage -Path $file
    $pkg = Get-AppxPackage -Name $name
    if (!$pkg -or $pkg.Status -ne 'Ok') { throw 'Preview installation failed' }
    $family = $pkg.PackageFamilyName
    $key = "HKCU:\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\$family\WallpaperAtlasStartup"
    function State { (Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue).State }
    function Open-Preview {
        Start-Process explorer.exe -ArgumentList "shell:AppsFolder\$family!Atlas"
        $deadline = (Get-Date).AddSeconds(60)
        $roots = @("$env:LOCALAPPDATA\WallpaperAtlas", "$env:LOCALAPPDATA\Packages\$family\LocalCache\Local\WallpaperAtlas")
        do {
            Start-Sleep -Milliseconds 500
            $app = Get-Process -Name AtlasOfImages -ErrorAction SilentlyContinue |
                Where-Object { $_.Path -eq (Join-Path $pkg.InstallLocation 'AtlasOfImages.exe') }
            if ($app -and $app.MainWindowTitle -eq 'Atlas of Images' -and $app.Responding) {
                foreach ($root in $roots) {
                    if (Test-Path "$root\atlas.log") {
                        $ready = @(Select-String -SimpleMatch 'Gallery ready:' -Path "$root\atlas.log")
                        if ($ready.Count -ge $launchNumber) {
                            Write-Host "Installed gallery ready on launch $launchNumber"
                            return $app
                        }
                    }
                }
            }
        } while ((Get-Date) -lt $deadline)
        foreach ($root in $roots) {
            if (Test-Path "$root\atlas.log") { Get-Content "$root\atlas.log" -Tail 30 }
        }
        throw 'Installed gallery did not finish loading'
    }
    Write-Host "Installed $name $($pkg.Version), startup before launch: $(State)"
    if ((State) -eq 2) { throw 'Startup enabled before first launch' }
    $launchNumber = 1
    $proc = Open-Preview
    $deadline = (Get-Date).AddSeconds(12)
    while ((State) -ne 2 -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 300 }
    Write-Host "Startup after first launch: $(State)"
    if ((State) -ne 2) {
        foreach ($root in @("$env:LOCALAPPDATA\WallpaperAtlas", "$env:LOCALAPPDATA\Packages\$family\LocalCache\Local\WallpaperAtlas")) {
            if (Test-Path "$root\atlas.log") { Get-Content "$root\atlas.log" -Tail 30 }
        }
        throw 'The packaged app did not enable its startup task'
    }
    $proc.Kill()
    $proc.WaitForExit()
    $launchNumber = 2
    $proc = Open-Preview
    if ((State) -ne 2) { throw 'Startup setting lost on relaunch' }
    Write-Host 'PASS: installed MSIX opted in on first launch and retained startup on relaunch'
} finally {
    if ($proc -and !$proc.HasExited) { $proc.Kill(); $proc.WaitForExit() }
    if ($pkg) { Remove-AppxPackage -Package $pkg.PackageFullName }
    if ($trusted) { Remove-Item -LiteralPath $trusted.PSPath }
    Remove-Item -LiteralPath $cert.PSPath -DeleteKey
}

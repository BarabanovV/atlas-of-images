# Atlas of Images for Ubuntu

## About

The Ubuntu App Center preview targets Ubuntu GNOME on amd64 and uses a strict Snap based on core26. Its provisional name is `atlas-of-images`. The Snap runs the shared Python app with the GNOME platform runtime, Ubuntu Tcl/Tk and Pillow. The source installation and Snap use separate profiles. Run only one wallpaper manager at a time.

The [Snap metadata](snap.yaml.in) contains the proposed English store summary and description. The [launcher](atlas-of-images.desktop) has localized comments. The app uses the public reviewed catalog, downloads images on demand and stores the profile under `$SNAP_USER_COMMON/data/wallpaper-atlas`. See [privacy](../../PRIVACY.md) and [image sources](../../SOURCES.md). The package includes metadata and the Atlas icon. It contains no collection artwork.

The Snap requests network access for catalog and image downloads, display and desktop interfaces for Tk, the panel and links, and GSettings access for changing the background. Its single-instance lock is private to the Snap. The source build's global keyboard shortcut is unavailable in this preview. Use the panel menu for the current wallpaper card. If Mutter denies access to display geometry, GNOME scales the image without the gradient.

## Install

Build in a clean Ubuntu 26.04 amd64 environment. Use the Python environment from the [source instructions](../../README.md#run-on-ubuntu-gnome). Install missing build and smoke-test tools on the test machine as needed.

```bash
sudo apt install snapd desktop-file-utils squashfs-tools bubblewrap xvfb xauth
sudo snap install core26
sudo snap install gnome-core26
```

From the repository root as a regular user, run:

```bash
.venv/bin/python -m unittest discover -s tests
./packaging/ubuntu/build.sh
version=$(.venv/bin/python -c 'from wallpaper_atlas import __version__; print(__version__)')
file="dist/atlas-of-images_${version}_amd64.snap"
./packaging/ubuntu/check.sh "$file"
```

The builder uses the system APT indexes and downloads the current Ubuntu dependencies into a temporary directory. It checks the public Pages manifest and snapshot before packing. Keep the artifact, SHA-256 and dependency checksums together. A later build can use newer dependencies or a newer catalog.

For a local, unsigned build, use a disposable GNOME test session. The following command skips Store signature verification and retains strict confinement.

```bash
sudo snap install --dangerous "$file"
```

## Check

The offline check uses core26, gnome-core26, Bubblewrap and Xvfb. It exercises the extracted runtime with a synthetic cached image, temporary settings and no network. It skips snapd connection checks and desktop-launch. It cannot verify AppArmor, actual GNOME changes, panel registration, login or Store acceptance.

Run the installed app in the test session:

```bash
snap connections atlas-of-images
snap run atlas-of-images
```

1. Confirm the runtime, network, display, GSettings and desktop connections. Check a fresh profile and online downloads. Compare light and dark wallpaper URIs and inspect the actual desktop on every screen and workspace.
2. Close the window. Verify one full five-minute rotation, panel actions, reopening, pause and quit. Relaunch while hidden and verify there is one instance. Check sign-in launch after a new login.
3. Check all four languages, offline behavior, an update with history preserved and removal. Record any missing interface or AppArmor denial before changing permissions.
4. Run the current Canonical review tools on the exact file. Confirm the intended publisher and name before registration. Prepare screenshots using cleared images and a clean profile, check credits and privacy links, and verify the release tag and source revision. Registration, upload and channel release are separate decisions. The package uses `grade: stable`. Uploading it for review does not release it to a channel.

## Uninstall

Disable sign-in launch, quit from the panel and choose another wallpaper in GNOME before removing the test Snap. Preserve a snapshot if needed.

```bash
sudo snap save atlas-of-images
sudo snap remove atlas-of-images
```

The local source installation has its own autostart entry and profile. Re-enable its rotation only after the Snap has stopped.

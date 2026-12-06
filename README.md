# Atlas of Images

Atlas of Images is a desktop wallpaper app that brings paintings and images from space to your desktop. Browse a randomized selection, read the image card, or let the app rotate wallpapers on a timer. The Windows preview has a tray menu and optional sign-in launch. Ubuntu GNOME support is experimental.

## Install Atlas of Images

The public Windows installer is pending. [GitHub Releases](https://github.com/BarabanovV/atlas-of-images/releases) is where downloadable releases will appear. The GitHub **Download ZIP** option gives you the source code.

To try Atlas today with Python installed, use the [Windows source preview](#windows-source-preview) or the [Ubuntu GNOME instructions](#run-on-ubuntu-gnome). Once Atlas opens, choose **Settings → Language → Català** to switch the interface to Catalan.

## What’s on my desktop?

The card shows the title, creator, date, and explanation where the source provides them. It links back to the source and shows available credits and usage terms. Descriptions use the original language when no translation is available. The development CLI can exclude catalog images from future rotations.

## A bounded cache

The app caches a few recent images and prepares one upcoming image when the window is open or rotation is running. It retains up to 100 browsing history entries separately from image files. If the connection drops, matching cached images can still be selected.

On Windows, paintings and space images are displayed in full with their original proportions. A gradient sampled from the image fills the rest of each monitor. The app preview shows the original image against a neutral surface and uses a thin outline to indicate the screen proportions.

### Display resolution

Windows reports the active resolution of each monitor when Atlas applies a wallpaper. Atlas renders a canvas at each reported size, so 1080p, 1440p, 4K, ultrawide, and portrait displays use their own dimensions. Ubuntu delegates proportional placement to GNOME.

The image cache caps the longest edge at 3840 pixels, without upscaling during caching. That cap is independent of the display resolution. The final canvas can be larger than the cached image, with fine detail limited by the source.

## Image sources

Atlas currently supports the Cleveland Museum of Art, a curated Museu Nacional d’Art de Catalunya selection via Wikimedia Commons, The Metropolitan Museum of Art, reviewed NASA Science images, and NASA Astronomy Picture of the Day. See [supported sources and planned additions](SOURCES.md) for available themes, credits, and reuse information.

## Project structure

- `wallpaper_atlas/` contains the shared catalog, network sources, SQLite library, image composition, CLI, and Tk interface.
- `wallpaper_atlas/platforms/` selects the wallpaper backend. `windows/` contains Windows wallpaper, tray, and sign-in integration. `ubuntu.py` applies wallpaper through the GNOME session.
- `packaging/windows/` contains Windows packaging. [BRAND.md](BRAND.md) documents the visual style.

To add another platform, implement a wallpaper backend and register it in `wallpaper_atlas/platforms/__init__.py`. Keep system APIs inside that backend. Add packaging and tray or startup integration in platform-specific modules.

## Windows source preview

1. Install [Python 3.12 or later](https://www.python.org/downloads/windows/) with Tk support.
2. Select **Code → Download ZIP** on GitHub and extract the ZIP.
3. Open the extracted folder containing `pyproject.toml`, choose **Open in Terminal**, and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m wallpaper_atlas gui
```

The 0.2.0 Store package includes a snapshot of the reviewed catalog and opens **All** for new profiles. Choose **Painting** for all reviewed paintings or one of six genres, or **Space** for all reviewed NASA images or one of seven topics. All 300 cards have titles and descriptions in English, Russian, Spanish and Catalan. The catalog keeps full museum descriptions where supplied and uses short editorial captions otherwise. Translations include machine translations. Existing source selections remain active until you choose a collection. Without a collection file, the app uses the existing source selection.

To try the [reviewed catalog](https://barabanovv.github.io/atlas-of-images/) in an isolated profile, run the following PowerShell commands from the checkout after installing the source preview. A source checkout needs an initial download. When a reviewed collection is active, Atlas checks GitHub Pages at startup and every 24 hours. It validates the manifest, checksums, source eligibility and categories before replacing the local snapshot. A failed download leaves the existing catalog in place. Images are downloaded on demand.

```powershell
New-Item -ItemType Directory -Force .\atlas-data | Out-Null
Invoke-WebRequest https://barabanovv.github.io/atlas-of-images/catalog/v1/collection.json -OutFile .\atlas-data\collection.json
.\.venv\Scripts\python.exe -m wallpaper_atlas --data-dir .\atlas-data gui
```

Run `python -m unittest discover -s tests` for offline collection checks. These use synthetic records and a temporary profile.

Use **Settings → Sources** to switch to live feeds and enable the Cleveland Museum of Art, the Museu Nacional d’Art de Catalunya selection, and NASA Astronomy Picture of the Day. Each source can contribute its entire supported catalog or only selected topics. Cleveland themes use catalog searches, MNAC themes are curated, and APOD groups are derived from image titles. The app shuffles matching images across enabled sources, prioritizes unseen items, and fetches more Cleveland and NASA catalog pages as the selection runs low. Overlapping topics do not give an image extra chances. **Previous** and **Next** also let you revisit images in the current browsing session.

Click **Set wallpaper** to apply the preview, or **Start** in the footer to fetch and apply a new image immediately and repeat at the interval chosen in Settings. Manual browsing and auto rotation both use the active collection or live feeds. Saving source changes leaves the preview in place and updates the next draw. Each source’s topic choices are saved even when it is off. Atlas of Images prepares one matching image in the background when the window is open or auto rotation is running. **Pause** cancels the timer. The interval and rotation state are remembered. Use **Open source** in the image card to visit the source record.

On Windows, closing the window hides it in the notification area while rotation continues. Click the tray icon to reopen the window. **Next wallpaper** applies a new image from your enabled sources, including when rotation is paused. **About this image** opens the card for the wallpaper last applied by Atlas. The menu also lets you pause rotation or quit. The **Start at Windows sign-in** switch in Settings enables background launch for the source build. In the packaged version, use **Windows startup settings…** after opening the application once.

On Windows, choose and save a combination under **Settings → Shortcut for About this image** to open that card from any window while Atlas is running. The shortcut is off by default.

Atlas works with Windows' native virtual desktop controls and needs no hotkey remapper. The Store build applies wallpapers to the active desktop. On Windows 11 build 26300 with one active display, the source build can also synchronize the wallpaper across virtual desktops.

The interface defaults to English. Choose English, Russian, Spanish, or Catalan in Settings. The choice is saved locally. You can also pass `gui --language en|ru|es|ca` with a single language code. Each field falls back to its original language if a translation is unavailable. **Settings → About Atlas of Images** shows the app version, author, and license.

The installed `atlas-of-images` command accepts the same arguments as `python -m wallpaper_atlas`. Use the CLI to fetch metadata or download images without changing the desktop:

```text
python -m wallpaper_atlas refresh cma --query landscape
python -m wallpaper_atlas refresh apod
python -m wallpaper_atlas list
python -m wallpaper_atlas next --source cma
python -m wallpaper_atlas current
python -m wallpaper_atlas block IMAGE_ID
```

## Run on Ubuntu GNOME

Use Ubuntu's regular GNOME session and Python 3.12 or later. These steps install Tk and run the shared interface inside a virtual environment:

```bash
sudo apt install python3-tk python3-venv
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m wallpaper_atlas gui
```

The experimental adapter sets the same picture for light and dark mode and uses GNOME's proportional `scaled` placement. Live GNOME Wayland behavior still needs verification on Ubuntu. Tray controls and sign-in launch are currently Windows features. Ordered exhibitions are planned.

## Local data

Atlas keeps settings, history, image metadata, exclusions, cached images, and rendered wallpapers in a per-user folder on each device.

- Windows uses `%LOCALAPPDATA%/WallpaperAtlas`.
- Ubuntu uses `${XDG_DATA_HOME:-~/.local/share}/wallpaper-atlas`.

Use `--data-dir PATH` before the command to select a separate profile. These source integrations need no API keys. The repository excludes local databases, cache directories, logs, build output, and common credential files. If you choose a custom profile, keep it outside the checkout.

## Build a Windows preview package

Use an x64 virtual environment created with standard CPython from [python.org](https://www.python.org/downloads/windows/), with the project dependencies and PyInstaller installed. With the Microsoft Windows SDK's x64 MakeAppx available, run:

```powershell
python -m pip install . "PyInstaller>=6,<7"
./packaging/windows/build.ps1 -MakeAppx "C:\path\to\x64\makeappx.exe"
```

The script builds a self-contained layout and writes `dist/AtlasOfImages-preview-x64.msix`. For a Store submission, pass the values from Partner Center via `-IdentityName`, `-Publisher`, and `-PublisherDisplayName`. The Store build writes `dist/AtlasOfImages-store-x64.msix` for upload. Microsoft signs the package during the Store publishing process. Test signed installation, startup after sign-in, and uninstallation before releasing it.

For a release, update `__version__` in [wallpaper_atlas/__init__.py](wallpaper_atlas/__init__.py). The About dialog and the Python package use this `X.Y.Z` version. The Windows build writes `X.Y.Z.0` into the MSIX manifest and rejects versions that cannot be represented in that format. For example, app version `1.0.1` becomes package version `1.0.1.0`.

## License

The application code is available under the [MIT License](LICENSE). Images retrieved through Atlas carry their own rights and credits. See [Image sources](SOURCES.md).

# Atlas of Images

Explore paintings, photography and space imagery on your desktop. Browse the catalog at your own pace or let Atlas change the wallpaper on a timer. Open the image card to learn about the work and visit its source.

## Install Atlas of Images

- **Windows x64:** Open [Atlas of Images in Microsoft Store](https://apps.microsoft.com/detail/9P7H7DM38NGN), select **Install**, then open Atlas from Start.
- **Ubuntu GNOME amd64:** Install [Atlas of Images from the Snap Store](https://snapcraft.io/atlas-of-images) or run `sudo snap install atlas-of-images`.

## Getting started

- Open **Catalog** to browse thumbnails, filter by section or explore a thematic collection. Atlas shows two works per row, or one in a narrow window. Use **View** for a single work with its story or a denser grid. Atlas remembers your choice. Select a work to see its details and choose **Set wallpaper**.
- Open **Auto rotation** to choose categories or build a personal list with **Add to my selection**. Pick an interval and start rotation. Favorites can appear more often. Excluded works stay out of rotation.
- Open **Settings** to choose a language, a background treatment and a shortcut for the information window.

The 0.3 series uses **Settings → Categories**. Store updates can arrive at different times. Both versions use [one catalog](docs/photography.md#one-catalog). Photography appears in 0.4.

## What’s on my desktop?

The card shows the title, creator, date, and explanation where the source provides them. It links back to the source and shows available credits and usage terms. Descriptions use the original language when no translation is available.

Open **Desktop** to see your current wallpaper. Its preview arrows and the left and right keys shuffle through your saved rotation categories or personal selection. They skip excluded works, favor works outside your recent wallpaper history and remember what you have browsed across tab visits in the same session. Reverse direction to retrace your previews. Inside a work opened from **Catalog** or **Favorites**, the arrows follow the list in order.

Browsing leaves the timer running. The countdown shows when the next change is due. While you browse, automatic changes leave your preview in place. Choose **Show current wallpaper** to return to the desktop image. **Set wallpaper** applies the visible preview and starts a full interval.

Starting with 0.5.2, mouse wheel steps in **Catalog** and **Favorites** blend into a smooth motion. Reverse the wheel to change direction immediately. Atlas respects the system preference for reduced motion.

The catalog filters only affect browsing. You can explore another section without changing what plays next. Open **Source and license** in a work's details to check the credit, source and reuse terms.

On Ubuntu, the window opens centered on the primary display at 75% of its width and height. In Settings you can choose the display under the pointer instead.

## How rotation chooses your next wallpaper

The timer and **Change wallpaper** draw from the same shuffled selection. At 1×, every available work gets one turn before the next cycle starts. A work in two selected collections still has one place. New works can join the current cycle. Restarting Atlas keeps your progress.

In **Settings**, choose how often favorites appear. At 2×, for example, a mixed selection of 10 works with two favorites takes 12 changes to complete. Atlas spaces out similar titles, creators and subjects when it can. It avoids consecutive repeats when there is another choice, so a lone favorite in a small selection may appear fewer times. If every work is a favorite, each gets an equal turn.

Previewing an image leaves the cycle alone. Setting a wallpaper yourself counts it once. Going back to the same image does not spend extra favorite turns. If an image cannot load, Atlas tries another and can reuse an earlier wallpaper from the cache. The missed image stays eligible.

Progress is local to your device and separate from the last 100 history entries. On upgrade, Atlas counts each distinct work in that history once toward the first cycle.

## A bounded cache

Starting with 0.5.1, the gallery loads visible thumbnails first. A small progress ring stays in place while Atlas retries a failed request up to twice. If a source asks Atlas to wait, other sources can still load. Choose **Retry thumbnail** on a tile to try again without leaving the catalog.

Atlas keeps gallery thumbnails separate from the full-size image cache. The full-size cache is limited to eight images and 250 MiB, with active files protected. Atlas retains up to 100 browsing history entries separately from image files. If the connection drops, matching cached images can still be selected.

Atlas keeps the full image in its original proportions on Windows and Ubuntu. In **Settings**, choose how to fill the space around it. **Glow** (the default) fades colors from the edges, **Gallery** adds a dark neutral surround, and **Blur** softly reflects the image. When the image fits the screen exactly, all three look the same.

The preview shows your choice immediately. Select **Set wallpaper** to apply it now, or wait for the next automatic change. Atlas remembers the choice across restarts.

### Display resolution

Windows reports the active resolution of each monitor when Atlas applies a wallpaper. Atlas renders a canvas at each reported size, so 1080p, 1440p, 4K, ultrawide, and portrait displays use their own dimensions. Ubuntu reads active modes from Mutter and uses the same background settings. Screens with the same aspect ratio share the highest-resolution canvas. For mixed aspect ratios, Atlas builds a spanned canvas with a separate composition at each screen’s logical position. If Mutter is unavailable, GNOME scales the original proportionally.

The image cache caps the longest edge at 3840 pixels, without upscaling during caching. That cap is independent of the display resolution. The final canvas can be larger than the cached image, with fine detail limited by the source.

## Image sources

Atlas includes paintings from museums and Wikimedia Commons, reviewed NASA imagery and [photography from Wikimedia Commons](docs/photography.md) under CC0 1.0 or selected versions of CC BY and CC BY-SA. See [supported sources](SOURCES.md) for available themes, credits and reuse information.

## Project structure

- `wallpaper_atlas/` contains the shared catalog, network sources, SQLite library, image composition, CLI, gallery controller and legacy Tk interface. Store builds use WebView2 on Windows and WebKitGTK on Ubuntu. The packaged gallery assets live under `docs/design/prototype/`. The source GUI command still opens Tk. See the [Ubuntu gallery guide](docs/design/ubuntu-gallery.md) for the development launcher.
- `wallpaper_atlas/platforms/` selects the wallpaper backend. `windows/` contains Windows wallpaper, tray, and sign-in integration. `ubuntu/` contains the GNOME equivalents.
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

Choose **Categories** in the main window or in Settings. Expand a section and select any combination of genres and topics. Under **Painting**, **Thematic collections** groups curated subjects such as Christmas and New Year. You can combine them with genres. The total counts each matching work once. **All** resets the selection. Cancel leaves the current selection unchanged. Atlas preserves earlier single-category choices and asks users of legacy feeds to choose categories explicitly. Missing categories never switch the app to a broader selection.

To try the [reviewed catalog](https://barabanovv.github.io/atlas-of-images/) in an isolated profile, run the following PowerShell commands from the checkout after installing the source preview. A source checkout downloads its first snapshot automatically. Atlas checks GitHub Pages at startup and every 15 minutes, including while running in the tray. Only a newer catalog version triggers a full catalog download. It validates the manifest, checksums, source eligibility and categories before replacing the local snapshot. A failed download leaves the existing catalog in place. Images are downloaded on demand.

```powershell
New-Item -ItemType Directory -Force .\atlas-data | Out-Null
Invoke-WebRequest https://barabanovv.github.io/atlas-of-images/catalog/v1/collection.json -OutFile .\atlas-data\collection.json
.\.venv\Scripts\python.exe -m wallpaper_atlas --data-dir .\atlas-data gui
```

Run `python -m unittest discover -s tests` for offline collection checks. These use synthetic records and a temporary profile.

Use **Add to favorites** on the card for the preview or in the tray for the applied wallpaper. In **Settings → Favorites**, remove saved works or choose a relative rotation weight (1×, 2×, 3× or 5×). The default is 2×. Categories and exclusions still apply. The app avoids immediate repeats when other works are available. Favorites stay in the local profile.

Use **Don’t show again** on the card to exclude the preview, or in the tray to exclude the applied wallpaper. You can undo immediately or restore individual works in **Settings → Excluded images**. Exclusions are personal to the local profile and survive cache cleanup and catalog refreshes.

Click **Set wallpaper** to apply the preview, or **Start** in the footer to fetch and apply a new image immediately and repeat at the interval chosen in Settings. Manual browsing and auto rotation both use the same saved categories. Atlas prepares up to two images while browsing and one while rotating in the background. **Pause** cancels the timer. The interval and rotation state are remembered. Use **Open source** in the image card to visit the source record.

On Windows, closing the window hides it in the notification area while rotation continues. Click the tray icon to reopen the window. **Next wallpaper** applies a new image from your selected categories, including when rotation is paused. **About this image** opens the card for the wallpaper last applied by Atlas. The menu also lets you pause rotation or quit.

Starting with 0.3.4, the Microsoft Store app requests background launch at sign-in when you first open a new profile. Use **Settings → Start at Windows sign-in** to change it. If Windows controls the setting, Atlas links to **Windows startup settings…**. A system policy may prevent changes. Updates preserve existing profiles. Sign-in launch and automatic wallpaper rotation are separate settings.

On Windows, choose and save a combination such as **Ctrl+Shift+I** under **Settings → Shortcut for About this image**. The shortcut is off by default. Press it to open the card and again to close it. **Esc** also closes the card.

Enable **Open the image card on the display under the pointer** in Settings to use the mouse location even when another display has focus. With the switch off, Atlas prefers the active window.

**Windows 0.4.2** fixes the card size on displays with different scaling. The card uses its own monitor’s scale, including when you drag it to another display. Short descriptions take less space and longer ones scroll. Expand **Source and license** for the credit, original record and usage terms. When Atlas applies a new wallpaper, the open card updates without taking focus and the details fold away.

Atlas works with Windows' native virtual desktop controls and needs no hotkey remapper. During automatic rotation, Atlas restores the last rendered wallpaper when Explorer reports a virtual desktop switch. This keeps the timer and history intact. If Explorer does not expose the active desktop or the screen sizes have changed, the next rotation applies the artwork normally. On Windows 11 build 26300, the source build can also share the largest canvas across virtual desktops when all displays have the same aspect ratio.

The interface defaults to English. Choose English, Russian, Spanish, or Catalan in Settings. The choice is saved locally. You can also pass `gui --language en|ru|es|ca` with a single language code. Each field falls back to its original language if a translation is unavailable. **Settings → About Atlas of Images** shows the app version, author, software license and supported photography licenses. Expand the photo license list to check supported versions.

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

Use the Ubuntu GNOME session with AppIndicators enabled and distribution Python 3.12 or later. Install the system bindings once:

```bash
sudo apt install python3-tk python3-venv python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 libglib2.0-bin x11-xserver-utils
```

From the checkout, create an environment with access to PyGObject. Install Pillow inside it so ImageTk is included. To start with the reviewed collection, fetch the verified public snapshot once in a new checkout:

```bash
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
python -m pip install --ignore-installed 'Pillow>=11'
python -m pip install -e .
python -c 'from wallpaper_atlas import collection as c; c.BUNDLED.exists() or c.refresh(c.BUNDLED.parent, "2000-01-01.0")'
python -m wallpaper_atlas gui
```

The snapshot is ignored by Git. Existing profiles keep their selections. Use `python -m wallpaper_atlas --data-dir /path/to/profile gui` to try a separate profile. On subsequent launches use the same virtual environment. A second launch with the same profile reopens its window. Opening Atlas from the indicator centers the main window on the primary display at 75% of its width and height.

**Check.** Choose **Set wallpaper** and check light and dark appearance. Start one-minute rotation, close the window and check the next change. Use the panel menu to reopen Atlas, apply the next wallpaper, see the last applied card, pause or quit. Closing quits if no indicator connects. If the indicator disconnects, Atlas restores the hidden window.

**Settings.** Starting with 0.3.4, the Snap creates a GNOME autostart entry on first opening a new profile. Disable it in Atlas settings. Updates preserve your choice. Source installations require opting in. Saving a shortcut adds a GNOME custom keybinding that invokes the running app. GNOME reserves it even while Atlas is closed. Choose an unused combination and check GNOME Keyboard settings for conflicts with system shortcuts. The shortcut is off by default.

**Remove the preview.** Turn off sign-in launch, set the shortcut to **Off** and save, then quit via the panel. Choose another wallpaper in GNOME before removing rendered files. Removing the virtual environment leaves the profile intact.

## Local data

Atlas keeps settings, history, image metadata, exclusions, cached images, and rendered wallpapers in a per-user folder on each device.

- Windows uses `%LOCALAPPDATA%/WallpaperAtlas`.
- Ubuntu uses `${XDG_DATA_HOME:-~/.local/share}/wallpaper-atlas`.

Use `--data-dir PATH` before the command to select a separate profile. These source integrations need no API keys. The repository excludes local databases, cache directories, logs, build output, and common credential files. If you choose a custom profile, keep it outside the checkout.

## Build an Ubuntu preview package

See the [Ubuntu Snap build and validation guide](packaging/ubuntu/README.md) for the strict package, its separate profile and the remaining GNOME checks.

## Build a Windows preview package

Use an x64 virtual environment created with standard CPython from [python.org](https://www.python.org/downloads/windows/), with the project dependencies and PyInstaller installed. With the Microsoft Windows SDK's x64 MakeAppx available, run:

```powershell
python -m pip install . "PyInstaller>=6,<7"
./packaging/windows/build.ps1 -MakeAppx "C:\path\to\x64\makeappx.exe"
```

The script builds a self-contained layout and writes `dist/AtlasOfImages-preview-x64.msix`. For a Store submission, pass the values from Partner Center via `-IdentityName`, `-Publisher`, and `-PublisherDisplayName`. The Store build writes `dist/AtlasOfImages-store-x64.msix` for upload. Microsoft signs the package during the Store publishing process. Test signed installation, startup after sign-in, and uninstallation before releasing it.

For a Store upload, run **Windows preview** manually on `main` with `store` enabled. Set the repository variables `ATLAS_PACKAGE_NAME`, `ATLAS_PACKAGE_PUBLISHER` and `ATLAS_PUBLISHER_DISPLAY_NAME` to the product identity from Partner Center. The build validates the public catalog, bundles it and keeps the tested unsigned package as a workflow artifact for one day. Submission to Microsoft is a separate step.

For a release, update `__version__` in [wallpaper_atlas/__init__.py](wallpaper_atlas/__init__.py). The About dialog and the Python package use this `X.Y.Z` version. The Windows build writes `X.Y.Z.0` into the MSIX manifest and rejects versions that cannot be represented in that format. For example, app version `1.0.1` becomes package version `1.0.1.0`.

## License

The application code is available under the [MIT License](LICENSE). Images retrieved through Atlas carry their own rights and credits. See [Image sources](SOURCES.md).

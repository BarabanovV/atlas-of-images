# Wallpaper Atlas

Wallpaper Atlas is a desktop app in development for Windows and Ubuntu. It changes your wallpaper and tells you what you're looking at. The first prototype lets you browse paintings and space images, read their cards, and set the selected image as your Windows wallpaper.

## Two ways to explore

- **Shuffle.** Pick one or more themes and let the app rotate through them. Set an interval much as you would in a wallpaper changer.
- **Mini-exhibitions.** Follow a short introduction and a curated sequence of works. Each image appears in a fixed order, and its card explains how it fits the theme. An exhibition on light in painting, for example, could show how different artists use the same technique.

Both modes can advance on a timer or run manually. Open the controls to go **Previous**, **Next**, or **Show information** at any time. The controls are available from a small desktop button and the system tray, with a shortcut to open them from the keyboard. The shortcut and its scope will be tested on both desktops.

## What’s on my desktop?

The card shows the title, creator, date, and explanation where the source provides them. It links back to the original and shows available credits and usage terms. You can save the image to a folder of your choice or choose **Don’t show again** to keep it out of future rotations. Descriptions appear in the source language, with a language choice where the source provides translations. On-demand translation can come later.

## A bounded cache

The app keeps the current wallpaper, a few recent images, and a small queue of upcoming ones within a configurable disk limit. A lightweight history can retain about 100 entries without keeping all their image files. Exclusions survive cache cleanup. If the connection drops, the app uses the images already queued and keeps the last wallpaper once the queue runs out.

For a 4K desktop, the app should check the actual image size and watch for borders already baked into the file. A wide image can be cropped to fill the screen. A tall painting can be shown whole against a neutral background.

On Windows, paintings are displayed in full with their original proportions. A gradient sampled from the painting fills the rest of each monitor. Space images use the fill layout.

## Initial sources

- **Painting.** Start with the Cleveland Museum of Art’s CC0 images and catalog data. Exhibitions can span any school, period, or region. [Museum API](https://www.clevelandart.org/open-access-api)
- **Space.** Start with still images from NASA’s Astronomy Picture of the Day. The feed supplies explanations and full-size image links when available. Credits and usage terms matter for each image, especially when it comes from a third party. [APOD feeds and API](https://api.nasa.gov/assets/files/apod/APOD-APIs-and-RSS-info.pdf) · [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)

Use official APIs and feeds where available. Keep the source link and any rights information with each record.

## Windows and Ubuntu

The first release targets Windows and Ubuntu with GNOME. The two versions share the same selection, exhibition, cache, history, and card logic. Wallpaper updates and desktop controls use each system’s desktop interfaces. The app runs under a regular user account and keeps its settings and cache in that user’s profile. The user chooses where to save favorites.

Test both desktop environments for timed rotation, manual controls, dark mode, monitor changes, and recovery after a restart. macOS can be considered when there is a machine to test it on.

## Run the Windows prototype

From the repository folder, use Python 3.12 or later with Tk installed:

```powershell
python -m pip install -e .
python -m wallpaper_atlas gui
```

Choose **Painting** or **Space**, use **Previous** and **Next** to browse, and click **Set wallpaper** to apply the preview. Use **Open source** to visit the original. Pause other wallpaper changers when trying this feature so they don't immediately replace the selected image.

The window uses English or Russian based on the system language. Pass `gui --language ru` or `gui --language en` to choose explicitly. Museum and NASA descriptions stay in the source language.

The CLI also supports fetching metadata and downloading images without changing the desktop:

```text
python -m wallpaper_atlas refresh cma --query landscape
python -m wallpaper_atlas refresh apod
python -m wallpaper_atlas list
python -m wallpaper_atlas next --source cma
python -m wallpaper_atlas current
python -m wallpaper_atlas block IMAGE_ID
```

Settings and cached assets are local. Use `--data-dir PATH` before the command to run against a separate catalog. Timer-based rotation, ordered exhibitions, tray integration, and the desktop shortcut are still planned. On Ubuntu GNOME/Wayland, the next integration task is to verify wallpaper updates and the available shortcut mechanisms in a local user session. Public Windows binaries require a separate packaging and signing decision.

# Wallpaper Atlas

Wallpaper Atlas is a planned desktop app for Windows and Ubuntu that changes your wallpaper and tells you what you're looking at. Choose a theme, set an interval, and let the next painting or space image find you. When something catches your eye, open its card to see what it is and where it came from.

## Two ways to explore

- **Shuffle.** Pick one or more themes and let the app rotate through them. Set an interval much as you would in a wallpaper changer.
- **Mini-exhibitions.** Follow a short introduction and a curated sequence of works. Each image appears in a fixed order, and its card explains how it fits the theme. An exhibition on light in painting, for example, could show how different artists use the same technique.

Both modes can advance on a timer or run manually. Open the controls to go **Previous**, **Next**, or **Show information** at any time. The controls are available from a small desktop button and the system tray, with a shortcut to open them from the keyboard. The shortcut and its scope will be tested on both desktops.

## What’s on my desktop?

The card shows the title, creator, date, and explanation where the source provides them. It links back to the original and shows available credits and usage terms. You can save the image to a folder of your choice or choose **Don’t show again** to keep it out of future rotations. Descriptions appear in the source language, with a language choice where the source provides translations. On-demand translation can come later.

## A bounded cache

The app keeps the current wallpaper, a few recent images, and a small queue of upcoming ones within a configurable disk limit. A lightweight history can retain about 100 entries without keeping all their image files. Exclusions survive cache cleanup. If the connection drops, the app uses the images already queued and keeps the last wallpaper once the queue runs out.

For a 4K desktop, the app should check the actual image size and watch for borders already baked into the file. A wide image can be cropped to fill the screen. A tall painting can be shown whole against a neutral background.

## Initial sources

- **Painting.** Start with the Art Institute of Chicago’s open-access images and catalog data. Exhibitions can span any school, period, or region. [Museum API](https://api.artic.edu/docs/)
- **Space.** Start with still images from NASA’s Astronomy Picture of the Day. The feed supplies explanations and full-size image links when available. Credits and usage terms matter for each image, especially when it comes from a third party. [APOD feeds and API](https://api.nasa.gov/assets/files/apod/APOD-APIs-and-RSS-info.pdf) · [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)

Use official APIs and feeds where available. Keep the source link and any rights information with each record.

## Windows and Ubuntu

The first release targets Windows and Ubuntu with GNOME. The two versions share the same selection, exhibition, cache, history, and card logic. Wallpaper updates and desktop controls use each system’s desktop interfaces. The app runs under a regular user account and keeps its settings and cache in that user’s profile. The user chooses where to save favorites.

Test both desktop environments for timed rotation, manual controls, dark mode, monitor changes, and recovery after a restart. macOS can be considered when there is a machine to test it on.

## Project status

This is the project manifesto. The app is in the planning stage.

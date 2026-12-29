# Desktop interaction preview

Open [index.html](index.html) directly in a modern desktop browser. The preview uses a small exhibition of linked museum and NASA web images. Opening it makes image requests to these hosts. Each detail page links to the original record. No desktop wallpaper, credentials, personal catalog, storage or system shortcuts are touched. Reload to reset the session. Use Settings to switch language or append `?lang=ru`, `?lang=es`, `?lang=ca` or `?lang=en` to the URL.

## Walkthrough

1. Press **/**, search for Monet, open a work and compare its title with the footer. Press **Escape** to return. Clear the query, try a section and switch **View** between two works, one work and a compact grid.
2. Add a work to **My selection**, mark another as a favorite and exclude one from rotation. Try **Undo**. The catalog filter shows excluded works for later restoration.
3. In **Settings**, switch to **My selection**. Remove the last item and check that rotation pauses. Choose categories to return to a broader pool, then press play.
4. Choose a background treatment. Open **Desktop** to see a pending change. Check **Simulate a failed apply** in Settings, open another work and set it. Check the footer before and after **Retry**.
5. While previewing another work, open **About this image** from the footer. It shows the last applied wallpaper. Press **Escape** to close. **Ctrl+Shift+I** toggles the label if the browser and OS pass the shortcut through. Some browsers reserve it for developer tools.
6. Set a one-minute interval and leave the reading window open. The next wallpaper updates its text. The main preview keeps its place.

This is a browser simulation for [design review](../profile.md). The screen is simulated at 16∶9 in detail. Surrounds approximate native rendering. The full catalog, subtopics, startup, tray, monitor placement, platform permissions and production downloads are outside this preview.

## Run the interaction checks

With Node.js, Playwright and its Chromium installed, run `node docs/design/prototype/check.cjs` from the repository root. Set `CHROME` to a local Chromium executable if needed. These are development tools for this preview only. The suite substitutes simple images in an offline context and checks navigation, timing, applied state, accessibility basics, recovery, compact layouts and all four locales. Inspect real image proportions separately with the linked previews.

For the desktop regression suite, follow the [source instructions](../../../README.md#windows-source-preview). The browser check and desktop suite cover different surfaces.

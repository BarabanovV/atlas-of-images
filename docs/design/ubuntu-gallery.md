# Ubuntu gallery trial

The development entry point runs the gallery on GNOME with GTK 3, WebKitGTK 4.1, PyGObject, Ayatana AppIndicator and the existing Python environment. Run it from a source checkout with the design assets present. This path is separate from the packaged Tk entry point. The trial uses GNOME wallpaper settings for real.

## Profile and launch

Close any other wallpaper changer before testing. Use a disposable directory containing a consistent SQLite backup of an existing Atlas profile and its validated collection.json. The last installed wallpaper must be present in that catalog. Copying cached images is optional. Do not point the command at your installed profile. Edits stay in the trial profile.

Run the following command with the path to your copy.

```bash
python -m wallpaper_atlas.platforms.ubuntu.gallery --data-dir /path/to/trial
```

Open the gallery from its indicator. Closing the main window hides it when the indicator is connected. Quit from the indicator. A second launch against the same directory requests activation. The client does not register sign-in startup. The OS may require a registered desktop application identity for global shortcuts. The information button and tray work independently. Ctrl+Shift+I toggles the reading window inside the app.

## Verify the interaction

1. Confirm the installed work, selected topics, interval and favorite weight before browsing. Open a different work. Its preview must leave the footer and wallpaper unchanged.
2. Use Set wallpaper. Compare the desktop and the read-only information window with the selected work. The native timer begins a new interval on success. A failed download should leave the old wallpaper active.
3. Filter the catalog to a different subject. Check that the rotation selection stays unchanged. Test a paused empty set, exclusions, favorites and an explicit manual set.
4. Hide the main window and watch a scheduled rotation. Reopen from the indicator and confirm the new work. Quit and reopen with the same profile to check persistence.

The client reads the validated catalog at launch. Photography remains empty until reviewed photographs and reader support are available. Live catalog refresh, thumbnail resource measurements, shortcut registration, mixed-display placement, sign-in startup, Windows integration and packaging require separate validation before distribution. The browser-only design checks use synthetic data. Real GNOME wallpaper changes require a separate hands-on check.

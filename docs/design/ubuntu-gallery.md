# Ubuntu gallery trial

The development entry point runs the gallery on GNOME with GTK 3, WebKitGTK 4.1, PyGObject, Ayatana AppIndicator and the existing Python environment. Run it from a source checkout with the design assets present. This path is separate from the packaged Tk entry point. The trial uses GNOME wallpaper settings for real.

## Profile and launch

Close any other wallpaper changer before testing. Use a disposable directory containing a consistent SQLite backup of an existing Atlas profile and its validated collection.json. The last installed wallpaper must be present in that catalog. Copying cached images is optional. Do not point the command at your installed profile. Edits stay in the trial profile.

Run the following command with the path to your copy.

```bash
python -m wallpaper_atlas.platforms.ubuntu.gallery --data-dir /path/to/trial
```

Open the gallery from its indicator. Closing the main window hides it when the indicator is connected. Quit from the indicator. A second launch against the same directory requests activation. The client does not register sign-in startup. Ctrl+Shift+I toggles the reading window inside Atlas. The information button and indicator work independently.

## Optional global shortcut

In Settings, choose **Enable in GNOME** and confirm the binding in the system dialog. The displayed key follows the shortcut GNOME grants. Add `--shortcut` to the launch command to restore an enabled binding on subsequent launches. If GNOME declines or the portal is unavailable, the local shortcut remains usable.

The first registration writes a hidden launcher named `io.github.BarabanovV.AtlasGalleryDev.desktop` to the user applications directory. The launcher points to this checkout and trial directory. It does not configure sign-in startup. A different launcher with the same ID is left untouched. If you move the checkout, inspect that development entry before registering again.

The pointer setting uses the primary monitor when disabled. On GNOME Wayland, the reading window uses XWayland for explicit monitor placement. Without XWayland the compositor controls placement.

## Verify the interaction

1. Confirm the installed work, selected topics, interval and favorite weight before browsing. The installed work shows a check until you change its background treatment. Use the preview arrows or Left and Right keys. The footer and wallpaper should stay unchanged.
2. Use Set wallpaper. Compare the desktop and the read-only information window with the selected work. The native timer begins a new interval on success. A failed download should leave the old wallpaper active.
3. Choose Space, open its topic menu and select a subject. Switch to Painting, then open Collections. Check that the subject resets and the rotation selection stays unchanged. Test a paused empty set, exclusions, favorites and an explicit manual set.
4. Hide the main window and watch a scheduled rotation. Reopen from the indicator and confirm the new work. Quit and reopen with the same profile to check persistence.
5. With Atlas hidden in the tray, toggle the reading window twice on each monitor. Check the pointer setting both ways. Expand Source and license and compare both links with the original record.
6. In Settings, open About to check the client version, catalog version, developer, software license and repository link.

The client reads the validated catalog at launch. Photography remains empty until reviewed photographs and reader support are available. Live catalog refresh, thumbnail resource measurements, packaged shortcut registration, mixed-display placement, sign-in startup, Windows integration and packaging require separate validation before distribution. The browser-only design checks use synthetic data. Real GNOME wallpaper changes require a separate hands-on check.

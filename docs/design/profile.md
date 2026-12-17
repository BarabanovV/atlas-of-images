# Atlas of Images · desktop design profile

[Photography section](photography.md) · Design review for [#50](https://github.com/BarabanovV/atlas-of-images/issues/50) · target 0.4.0 · [Open the prototype](prototype/index.html) locally · [Review steps](prototype/README.md)

## People and context

Someone at a desk might want to find one particular work, or leave Atlas in the tray for hours and learn about an unfamiliar image when it appears. Give both paths equal weight. A wrong wallpaper, a lost selection and an unexpected change while reading cost trust. The relative frequency of these paths, familiarity with museum collections and assistive technology needs remain unknown. This is a design brief, without usability study data.

Design for a mouse and keyboard on Windows and Ubuntu GNOME. Account for small windows, large text, multiple displays, different scale factors, four interface languages and intermittent connectivity. Keep a working wallpaper and the last usable catalog when loading fails. Preserve artist names, institutions, credit lines and the original source language when field translations are unavailable.

## Starting point in 0.3.9

The [native window](../../wallpaper_atlas/desktop.py) browses one preview at a time. [Category controls](../../wallpaper_atlas/source_dialog.py), [rotation](../../wallpaper_atlas/rotation.py), favorites, exclusions and the tray already exist. The [current behavior](../../README.md#whats-on-my-desktop) includes a separate information window with a source link. The [brand guide](../../BRAND.md) supplies the arch and disc, paper, oxblood and museum typography. A thumbnail browser and a handpicked rotation set are design proposals.

## Review goals

| Intention | Path and visible result | Recovery |
| --- | --- | --- |
| Find a work | Catalog → section, title or artist → full preview with artist and source. The footer keeps showing the installed wallpaper. | Back or Escape restores the search, scroll position and keyboard focus. A zero-result state offers to clear filters. |
| Change wallpaper | Set wallpaper applies the visible work and starts a full interval. A pending background treatment is labeled. | A failed attempt leaves the previous wallpaper in place. Retry uses the same work. |
| Let Atlas choose | Settings → categories or My selection → see eligible count → resume. Exclusions take precedence. Favorites increase relative probability among eligible works. | Empty sets pause rotation. Never widen a saved choice to fill it. Restore exclusions from the filtered list. |
| Identify a wallpaper | The information button or shortcut opens a reading window for the last successful change, even during browsing. | Closing returns focus. Another successful change updates the label. Source and license expand together. Editing stays in the main window. |

## Composition

Give each row of works a common baseline, preserve the full image and place names and dates below. Keep the title and description in reading order. Use Georgia or a local serif fallback for titles, system sans for actions and body text. Reserve the strongest action in the detail view for applying the wallpaper. Show the installed work with a display badge in the grid and a check in the detail view. Place preview arrows on the image and label the wallpaper change in the footer. Distinguish a filled heart from a check for My selection. Use a visible keyboard outline.

At smaller sizes, shorten navigation to icons with accessible names, reduce the number of columns and stack the detail pane below the image. Keep the footer visible. Size the reading window to its content within the available height. Allow scrolling for long descriptions and a single close control. In the native client keep the reading window independent and honor the selected monitor policy.

## Decisions to test before native integration

- Start the review in Catalog. Ask a first-time user to pause the timer and identify the installed work without leaving a search. If they cannot, test Desktop as the initial view.
- Ask someone to rotate only two works, favorite a third and exclude one of the two. Check whether they can predict the next eligible image and undo the exclusion. The handpicked set and resume-with-time-remaining behavior are experiments.
- Check whether the collapsed source and license links are discoverable from the tray. Check long credits, mixed DPI, keyboard order, pressed states, large text and offline recovery on both platforms.
- Preserve the existing category hierarchy, theme rules, startup behavior, shortcut permissions and local profile during implementation. The browser preview explores top-level sections. The Ubuntu trial adds section-specific refinements, a separate thematic collection picker and an independent rotation selection. Measure thumbnail traffic, decoding and memory with the full catalog, including hidden rotation. Validate a bounded cache separately from native wallpaper history.

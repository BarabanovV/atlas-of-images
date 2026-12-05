import tkinter as tk
from tkinter import ttk

from .catalog import SOURCE_NAMES, SOURCE_TOPICS, SourcePreference
from .widgets import switch


def choose_catalog(parent, strings, preferences, on_save, switch_images):
    dialog = tk.Toplevel(parent)
    dialog.title(strings["sources"])
    dialog.transient(parent)
    dialog.resizable(False, False)
    style = ttk.Style(dialog)
    sheet = ttk.Frame(dialog, padding=18)
    sheet.pack(fill="both", expand=True)
    ttk.Label(sheet, text=strings["catalog_hint"], style="Hint.TLabel").pack(anchor="w", pady=(0, 12))

    catalogs = ttk.Frame(sheet)
    catalogs.pack(fill="x")
    catalogs.columnconfigure((0, 1), weight=1)
    controls = {}
    for index, (source, topics) in enumerate(SOURCE_TOPICS.items()):
        section = tk.Frame(catalogs, background=style.lookup(".", "background"), highlightthickness=1,
                           highlightbackground=style.lookup(".", "bordercolor"), takefocus=False)
        section.grid(row=index // 2, column=index % 2,
                     columnspan=2 if index == len(SOURCE_TOPICS) - 1 and index % 2 == 0 else 1,
                     sticky="new", padx=(0, 9) if index == 0 else (0, 0), pady=(0, 9))
        header = ttk.Frame(section, padding=(12, 8, 8, 0))
        header.pack(fill="x")
        ttk.Label(header, text=SOURCE_NAMES[source], style="Section.TLabel").pack(side="left", padx=(0, 10))
        body = ttk.Frame(section, padding=(12, 0, 12, 8))
        body.pack(fill="x")
        preference = preferences[source]
        enabled = tk.BooleanVar(dialog, value=preference.enabled)
        mode = tk.StringVar(dialog, value="all" if preference.entire_catalog else "topics")
        flags = {topic: tk.BooleanVar(dialog, value=topic in preference.topics) for topic in topics[1:]}
        mode_buttons = []
        topic_buttons = []
        topic_grid = ttk.Frame(body)
        toggle = switch(header, switch_images, variable=enabled,
                        text=SOURCE_NAMES[source], compound="image")
        toggle.pack(side="right")

        def update(enabled=enabled, mode=mode, modes=mode_buttons, options=topic_buttons, topics=topic_grid):
            for button in modes:
                button.state(["!disabled"] if enabled.get() else ["disabled"])
            show_topics = enabled.get() and mode.get() == "topics"
            for button in options:
                button.state(["!disabled"] if show_topics else ["disabled"])
            if show_topics:
                topics.grid()
            else:
                topics.grid_remove()

        toggle.configure(command=update)
        modes_row = ttk.Frame(body)
        modes_row.grid(row=0, sticky="w", pady=(5, 3))
        for value, key in (("all", "entire_catalog"), ("topics", "selected_topics")):
            button = ttk.Radiobutton(modes_row, text=strings[key], variable=mode, value=value,
                                     command=update)
            button.pack(side="left", padx=(0, 14))
            mode_buttons.append(button)
        topic_grid.grid(row=1, sticky="w")
        for index, (topic, checked) in enumerate(flags.items()):
            button = ttk.Checkbutton(topic_grid, text=strings[topic], variable=checked)
            button.grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 14), pady=1)
            topic_buttons.append(button)
        if source == "apod":
            ttk.Label(body, text=strings["nasa_hint"], style="Hint.TLabel").grid(row=2, sticky="w", pady=(5, 0))
        if source == "mnac":
            ttk.Label(body, text=strings["mnac_hint"], style="Hint.TLabel").grid(row=2, sticky="w", pady=(5, 0))
        controls[source] = (enabled, mode, flags)
        update()

    status = tk.StringVar(dialog, value="")
    ttk.Label(sheet, textvariable=status, style="Hint.TLabel").pack(anchor="w", pady=(5, 2))
    actions = ttk.Frame(sheet)
    actions.pack(fill="x")

    def save():
        chosen = {}
        for source, (enabled, mode, flags) in controls.items():
            preference = SourcePreference(enabled.get(), mode.get() == "all",
                                          tuple(topic for topic, checked in flags.items() if checked.get()))
            if preference.enabled and not (preference.entire_catalog or preference.topics):
                status.set(strings["empty_selection"])
                return
            chosen[source] = preference
        if not any(preference.enabled for preference in chosen.values()):
            status.set(strings["empty_selection"])
        elif on_save(chosen):
            dialog.destroy()
        else:
            status.set(strings["selection_error"])

    ttk.Button(actions, text=strings["save_selection"], style="Accent.TButton",
               command=save).pack(side="right")
    ttk.Button(actions, text=strings["cancel"], command=dialog.destroy).pack(side="right", padx=(0, 6))
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    dialog.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - dialog.winfo_reqwidth()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - dialog.winfo_reqheight()) // 2
    dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
    dialog.grab_set()
    dialog.focus_set()
    return dialog

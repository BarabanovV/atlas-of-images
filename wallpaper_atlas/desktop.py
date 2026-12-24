from concurrent.futures import CancelledError, ThreadPoolExecutor
from contextlib import closing
import json
import logging
from math import ceil
from time import monotonic
import os
from pathlib import Path
import sqlite3
import sys
from threading import Event
import tkinter as tk
from tkinter import font, messagebox, ttk
import webbrowser

from PIL import Image, ImageTk

from . import APP_NAME, REPOSITORY_URL, __version__
from .atlas import AllExcluded, prepare_discovery
from .branding import icon_image
from .collection import Selection, as_image, load, refresh, saved_categories
from .composition import BACKGROUND_STYLES, DEFAULT_STYLE, compose_wallpaper
from .library import Library, data_directory
from .rotation import Rotation
from .localization import LANGUAGES, STRINGS
from .platforms import set_wallpaper
from .source_dialog import choose_catalog, image_list
from .platforms.shortcut import KEYS, MODIFIERS, Shortcut
from .widgets import switch, switch_style


PAPER = "#F5F0E7"
SURFACE = "#FFFCF6"
MAT = "#EBE3D6"
INK = "#272320"
MUTED = "#66594F"
BORDER = "#CDB99D"
DIVIDER = "#DED2C2"
OXBLOOD = "#622D3B"
OXBLOOD_HOVER = "#4E202D"
OUTLINE = "#8B7864"
INTERVALS = ("1", "5", "10", "15", "30", "60")
logger = logging.getLogger(__name__)


def set_window_icon(root: tk.Tk):
    icons = [ImageTk.PhotoImage(icon_image(size), master=root) for size in (64, 32, 16)]
    root.iconphoto(True, *icons)


def preload_next(directory: Path, selection, exclude, stop: Event, previous=None):
    if previous is not None:
        exclude = (*exclude, previous.result()["id"])
    if stop.is_set():
        raise CancelledError()
    library = Library(directory)
    try:
        row, _ = prepare_discovery(library, selection, exclude, stop=stop)
        return dict(row)
    finally:
        library.close()


def load_card(directory: Path, selection, selected_id: int | None, exclude: int | None,
              preload=None, *, stop=None, preview=None):
    library = Library(directory)
    try:
        new_image = selected_id is None
        turn = None
        if preload is not None:
            try:
                prepared = preload.result()
                if prepared["id"] != exclude:
                    selected_id = prepared["id"]
                    turn = prepared.get("turn")
            except (OSError, ValueError, CancelledError):
                logger.debug("Background image loading failed; retrying discovery", exc_info=True)
        if selected_id is None:
            row, path = prepare_discovery(library, selection, exclude, stop=stop)
        else:
            row = library.image(selected_id)
            if row is None:
                raise ValueError("This image is missing from the catalog.")
            if row["blocked"]:
                row, path = prepare_discovery(library, selection, exclude, stop=stop)
            else:
                path = library.prepare(row)
                row = dict(row, turn=turn)
        if new_image and stop is None:
            library.select(row["id"])
        library.trim_cache(protected=path, preview=preview)
        return dict(row), path
    finally:
        library.close()


def fit_preview(path, frame, style):
    with Image.open(path) as image:
        image.draft("RGB", frame)
        return compose_wallpaper(image, frame, style)


class Desktop:
    def __init__(self, root: tk.Tk, directory: Path, language: str,
                 image_id: int | None, *, auto: bool = False, interval: str = "10"):
        self.root = root
        self.directory = directory
        self.language = language
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.collection = load(directory)
        with closing(Library(directory)) as library:
            self.keys = saved_categories(library)
            style = library.preference("background_style")
            self.background_style = style if style in BACKGROUND_STYLES else DEFAULT_STYLE
            self.follow_pointer = library.preference("follow_pointer") == "1"
            self.favorite_ids = {row["id"] for row in library.favorites()}
            applied = library.applied()
            self.applied_id = applied["id"] if applied and not applied["blocked"] else None
        self.refreshing = False
        self.selection = self.current_selection()
        self.status = "loading"
        self.ids = [] if image_id is None else [image_id]
        self.cursor = -1
        self.current = None
        self.photo = None
        self.preview_job = None
        self.preview_future = None
        self.preview_worker = ThreadPoolExecutor(max_workers=1)
        self.preload_job = None
        self.prefetch = ThreadPoolExecutor(max_workers=1)
        self.upcoming = []
        self.busy = False
        self.auto = auto
        self.interval = interval
        self.rotation_job = None
        self.rotation = None
        self.browsing = False
        self.countdown_job = None
        self.tray = None
        self.ubuntu_session = None
        self.wallpaper_hotkey = None
        self.portal_shortcut = None
        self.hotkey_unavailable = False
        self.settings = None
        self.wallpaper_info = None
        self.info_favorite = None
        self.info_item = None

        root.title(APP_NAME)
        root.configure(background=PAPER)
        scale = max(1.0, float(root.tk.call("tk", "scaling")) * 72 / 96)
        self.ui_scale = scale
        self.preview_ratio = None
        if sys.platform == "linux":
            self.place_main_window()
        else:
            width = min(round(1060 * scale), round(root.winfo_screenwidth() * 0.9))
            height = min(round(660 * scale), round(root.winfo_screenheight() * 0.85))
            root.geometry(f"{width}x{height}")
            root.minsize(min(width, 720), min(height, 420))

        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        family = "Segoe UI" if os.name == "nt" else font.nametofont("TkDefaultFont").actual("family")
        available_fonts = set(font.families(root))
        serif = next((name for name in ("Georgia", "DejaVu Serif", "Liberation Serif")
                      if name in available_fonts), family)
        self.style.configure(".", font=(family, 10), background=PAPER, foreground=INK,
                             bordercolor=BORDER, focuscolor=OXBLOOD, lightcolor=PAPER,
                             darkcolor=PAPER, troughcolor=MAT)
        self.style.configure("TButton", padding=(11, 7), bordercolor=BORDER,
                             background=SURFACE, foreground=INK)
        self.style.map("TButton", background=[("disabled", PAPER), ("active", MAT)],
                       foreground=[("disabled", MUTED)], bordercolor=[("focus", OXBLOOD)])
        self.style.configure("Quiet.TButton", background=PAPER, bordercolor=PAPER)
        self.style.configure("Accent.TButton", background=OXBLOOD, foreground=SURFACE,
                             bordercolor=OXBLOOD, lightcolor=OXBLOOD, darkcolor=OXBLOOD,
                             focuscolor=SURFACE)
        self.style.map("Accent.TButton",
                       background=[("disabled", MAT), ("active", OXBLOOD_HOVER)],
                       foreground=[("disabled", MUTED), ("!disabled", SURFACE)],
                       bordercolor=[("disabled", BORDER), ("!disabled", OXBLOOD)])
        self.style.configure("TCombobox", padding=(7, 4), background=MAT, arrowcolor=OXBLOOD)
        self.style.map("TCombobox", fieldbackground=[("readonly", SURFACE)],
                       foreground=[("disabled", MUTED), ("readonly", INK)],
                       selectbackground=[("readonly", SURFACE)], selectforeground=[("readonly", INK)],
                       bordercolor=[("focus", OXBLOOD)])
        root.option_add("*TCombobox*Listbox.background", SURFACE)
        root.option_add("*TCombobox*Listbox.foreground", INK)
        root.option_add("*TCombobox*Listbox.selectBackground", OXBLOOD)
        root.option_add("*TCombobox*Listbox.selectForeground", SURFACE)
        for control in ("TCheckbutton", "TRadiobutton"):
            self.style.map(control, background=[("active", MAT)],
                           indicatorcolor=[("disabled", MAT), ("selected", OXBLOOD), ("!selected", SURFACE)])
        self.style.configure("TSeparator", background=DIVIDER)
        self.style.configure("Vertical.TScrollbar", background=MAT, arrowcolor=MUTED,
                             bordercolor=DIVIDER, arrowsize=11)
        self.style.configure("Brand.TLabel", font=(serif, 22), foreground=OXBLOOD)
        self.style.configure("Section.TLabel", font=(family, 10, "bold"), foreground=OXBLOOD)
        self.style.configure("Hint.TLabel", foreground=MUTED, font=(family, 9))
        self.switch_images = switch_style(root, scale)
        self.article_fonts = (family, serif)
        self.text_scale = 1.0

        controls = ttk.Frame(root, padding=(20, 12, 20, 14))
        controls.pack(fill="x")
        self.settings_button = ttk.Button(controls, command=self.open_settings, style="Quiet.TButton")
        self.settings_button.pack(side="right")
        navigation = ttk.Frame(controls)
        navigation.pack(side="left", padx=(0, 12))
        self.buttons = {
            "previous": ttk.Button(navigation, command=lambda: self.navigate(-1)),
            "next": ttk.Button(navigation, command=lambda: self.navigate(1)),
            "apply": ttk.Button(controls, command=self.apply_current, style="Accent.TButton"),
        }
        self.buttons["previous"].pack(side="left", padx=(0, 3))
        self.buttons["next"].pack(side="left")
        self.buttons["apply"].pack(side="left")

        self.browse = ttk.Button(controls, command=self.open_catalog)
        self.browse.pack(side="left", padx=10)
        self.selection_label = ttk.Label(root, style="Hint.TLabel", padding=(20, 0, 20, 5))
        self.selection_label.pack(fill="x")
        self.selection_label.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(60, e.width - 40)))

        footer = ttk.Frame(root, padding=(20, 4, 20, 10))
        footer.pack(side="bottom", fill="x")
        ttk.Separator(footer).pack(fill="x", pady=(0, 7))
        footer_row = ttk.Frame(footer)
        footer_row.pack(fill="x")
        self.status_label = ttk.Label(footer_row, style="Hint.TLabel")
        self.excluded_link = ttk.Button(footer_row, command=self.open_exclusions, style="Quiet.TButton")
        self.status_label.pack(side="left")
        self.status_label.configure(wraplength=round(280 * scale))
        self.auto_button = ttk.Button(footer_row, command=self.toggle_rotation, style="Quiet.TButton")
        self.auto_button.pack(side="right")
        self.rotation_label = ttk.Label(footer_row, style="Hint.TLabel")
        self.rotation_label.pack(side="right", padx=(0, 8))
        body = ttk.Frame(root, padding=(20, 0, 20, 0))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3, uniform="columns")
        body.columnconfigure(1, weight=2, uniform="columns")
        body.rowconfigure(1, weight=1)
        heading = ttk.Frame(body)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.preview_label = ttk.Label(heading, style="Section.TLabel")
        self.preview_label.pack(side="left")
        self.on_desktop = ttk.Label(heading, style="Hint.TLabel")
        self.return_button = ttk.Button(heading, style="Quiet.TButton", command=self.show_applied)
        self.loading_bar = ttk.Progressbar(heading, mode="indeterminate", length=round(90 * scale))
        self.info_label = ttk.Label(body, style="Section.TLabel")
        self.info_label.grid(row=0, column=1, sticky="w", padx=(14, 0), pady=(0, 6))
        self.preview = tk.Canvas(body, width=1, height=1, background=MAT,
                                 highlightthickness=0)
        self.preview.grid(row=1, column=0, sticky="nsew")
        self.outline_label = ttk.Label(body, style="Hint.TLabel")
        self.outline_label.grid(row=2, column=0, sticky="w", pady=(6, 0))
        card = ttk.Frame(body)
        card.grid(row=1, column=1, sticky="nsew", padx=(14, 0))
        self.exclude_button = ttk.Button(card, command=self.exclude_current, style="Quiet.TButton")
        self.exclude_button.pack(side="bottom", anchor="w")
        self.favorite_button = ttk.Button(card, command=self.favorite_current, style="Quiet.TButton")
        self.favorite_button.pack(side="bottom", anchor="w")
        self.source_button = ttk.Button(card, command=self.open_source, style="Quiet.TButton", takefocus=True)
        self.source_button.pack(side="bottom", anchor="w", pady=(4, 0))
        article_frame = ttk.Frame(card)
        article_frame.pack(fill="both", expand=True)
        self.article = self.make_article(article_frame)
        self.refresh_text_scale()

        self.preview.bind("<Configure>", self.schedule_preview)
        self.preview.bind("<Unmap>", self.release_preview)
        self.preview.bind("<Unmap>", self.update_indicator, add="+")
        self.preview.bind("<Map>", self.update_indicator, add="+")
        self.preview.bind("<Map>", self.schedule_preview)
        self.preview.bind("<Map>", self.update_countdown, add="+")
        root.bind("<Alt-Left>", lambda _: self.navigate(-1))
        root.bind("<Alt-Right>", lambda _: self.navigate(1))
        self.translate()
        self.update_controls()
        root.after_idle(lambda: self.navigate(1, automatic=self.auto and image_id is None))

    def refresh_text_scale(self):
        if sys.platform != "linux":
            return
        from .platforms.ubuntu.typography import display_scales

        family, serif = self.article_fonts
        self.canvas_scale, scale = display_scales(self.root, family, self.screens)
        if scale == self.text_scale:
            return
        self.text_scale = scale
        self.style.configure(".", font=(family, round(10 * scale)))
        self.style.configure("Brand.TLabel", font=(serif, round(22 * scale)))
        self.style.configure("Section.TLabel", font=(family, round(10 * scale), "bold"))
        self.style.configure("Hint.TLabel", font=(family, round(9 * scale)))
        self.set_article_fonts(self.article)
        if self.wallpaper_info is not None and self.wallpaper_info.winfo_exists():
            self.set_article_fonts(self.info_article)

    def set_article_fonts(self, article):
        family, serif = self.article_fonts
        article.configure(font=(family, round(11 * self.text_scale)))
        article.tag_configure("title", font=(serif, round(21 * self.text_scale)), foreground=INK, spacing3=12)
        article.tag_configure("meta", foreground=MUTED)
        article.tag_configure("rights", font=(family, round(9 * self.text_scale)), foreground=MUTED)

    def make_article(self, parent):
        article = tk.Text(parent, wrap="word", state="disabled", width=1, height=1,
                          background=SURFACE, foreground=INK,
                          relief="flat", highlightthickness=0,
                          padx=round(22 * self.ui_scale), pady=round(18 * self.ui_scale),
                          spacing1=2, spacing3=4)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=article.yview)
        article.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        article.pack(side="left", fill="both", expand=True)
        self.set_article_fonts(article)
        return article

    @property
    def strings(self):
        return STRINGS[self.language]

    def preference(self, key: str, value: str):
        library = Library(self.directory)
        try:
            library.set_preference(key, value)
        finally:
            library.close()

    def change_interval(self, _event):
        chosen = self.interval_picker.get()
        try:
            self.preference("rotation_interval", chosen)
        except sqlite3.Error:
            self.interval_picker.set(self.interval)
            self.settings_error.set(self.strings["preference_error"])
            return
        self.settings_error.set("")
        self.interval = chosen
        self.schedule_rotation(reset=True)

    def change_startup(self):
        if os.name == "nt":
            from .platforms.windows.startup import set_startup
        else:
            from .platforms.ubuntu.startup import set_startup

        enabled = self.start_at_login.get()
        try:
            set_startup(self.directory, enabled)
        except OSError:
            self.start_at_login.set(not enabled)
            self.settings_error.set(self.strings["preference_error"])
        else:
            self.settings_error.set("")

    def save_wallpaper_hotkey(self):
        strings = self.strings
        modifier = self.hotkey_modifier.get()
        shortcut = (None if self.hotkey_modifier.current() == 0 else
                    Shortcut.parse(f"{modifier}+{self.hotkey_key.get()}"))
        if self.hotkey_modifier.current() != 0 and shortcut is None:
            self.settings_error.set(strings["hotkey_choose_key"])
            return
        try:
            if os.name == "nt":
                self.wallpaper_hotkey.change(shortcut, lambda value: self.preference("wallpaper_hotkey", value))
            else:
                self.wallpaper_hotkey.change(shortcut)
        except OSError:
            self.settings_error.set(strings["hotkey_conflict" if os.name == "nt" else "ubuntu_hotkey_error"])
        except sqlite3.Error:
            self.settings_error.set(strings["preference_error"])
        else:
            self.hotkey_unavailable = False
            self.settings_error.set("")

    def change_monitor(self):
        value = self.pointer_option.get()
        try:
            self.preference("follow_pointer", "1" if value else "0")
        except sqlite3.Error:
            self.pointer_option.set(self.follow_pointer)
            self.settings_error.set(self.strings["preference_error"])
        else:
            self.follow_pointer = value
            self.settings_error.set("")

    def change_background(self):
        value = self.background_option.get()
        try:
            self.preference("background_style", value)
        except sqlite3.Error:
            self.background_option.set(self.background_style)
            self.settings_error.set(self.strings["preference_error"])
        else:
            self.background_style = value
            self.settings_error.set("")
            self.release_preview()
            self.schedule_preview()

    def background_controls(self, sheet):
        group = ttk.Frame(sheet)
        group.grid(row=5, columnspan=2, sticky="ew", pady=(6, 0))
        self.background_label = ttk.Label(group, style="Section.TLabel")
        self.background_label.grid(row=0, columnspan=3, sticky="w")
        self.background_option = tk.StringVar(group, value=self.background_style)
        self.background_choices = {}
        for column, style in enumerate(BACKGROUND_STYLES):
            group.columnconfigure(column, weight=1, uniform="background")
            choice = ttk.Radiobutton(group, variable=self.background_option, value=style,
                                     compound="top", command=self.change_background)
            choice.grid(row=1, column=column, pady=5, padx=3)
            self.background_choices[style] = choice
        self.background_hint = ttk.Label(group, style="Hint.TLabel", wraplength=round(340 * self.ui_scale))
        self.background_hint.grid(row=2, columnspan=3, sticky="w")
        if self.current:
            size = round(86 * self.ui_scale), round(48 * self.ui_scale)
            try:
                with Image.open(self.current[1]) as image:
                    image.draft("RGB", size)
                    for style, choice in self.background_choices.items():
                        sample = compose_wallpaper(image, size, style)
                        choice.image = ImageTk.PhotoImage(sample, master=group)
                        choice.configure(image=choice.image)
            except (OSError, ValueError, Image.DecompressionBombError):
                logger.debug("Background samples unavailable", exc_info=True)

    def open_settings(self):
        if self.settings is not None and self.settings.winfo_exists():
            return
        dialog = self.settings = tk.Toplevel(self.root)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        sheet = ttk.Frame(dialog, padding=20)
        sheet.pack(fill="both", expand=True)
        self.language_label = ttk.Label(sheet)
        self.language_label.grid(row=0, column=0, sticky="w", pady=6)
        self.language_picker = ttk.Combobox(sheet, values=list(LANGUAGES.values()), state="readonly", width=14)
        self.language_picker.grid(row=0, column=1, sticky="e", padx=(20, 0))
        self.language_picker.bind("<<ComboboxSelected>>", self.choose_language)
        self.interval_label = ttk.Label(sheet)
        self.interval_label.grid(row=1, column=0, sticky="w", pady=6)
        self.interval_picker = ttk.Combobox(sheet, values=INTERVALS, state="readonly", width=5)
        self.interval_picker.set(self.interval)
        self.interval_picker.grid(row=1, column=1, sticky="e")
        self.interval_picker.bind("<<ComboboxSelected>>", self.change_interval)
        self.startup_control = None
        if os.name == "nt":
            from .platforms.windows.startup import is_packaged, packaged_startup, startup_enabled

            enabled = packaged_startup() if is_packaged() else startup_enabled()
            self.system_startup_only = enabled is None
            if self.system_startup_only:
                self.startup_control = ttk.Button(sheet, style="Quiet.TButton",
                                                  command=lambda: os.startfile("ms-settings:startupapps"))
            else:
                self.start_at_login = tk.BooleanVar(dialog, value=enabled)
                self.startup_control = switch(sheet, self.switch_images,
                                              variable=self.start_at_login, command=self.change_startup)
        elif self.ubuntu_session is not None:
            from .platforms.ubuntu.startup import startup_enabled

            self.start_at_login = tk.BooleanVar(dialog, value=startup_enabled(self.directory))
            self.startup_control = switch(sheet, self.switch_images, variable=self.start_at_login,
                                          command=self.change_startup)
        if self.startup_control is not None:
            self.startup_control.grid(row=2, columnspan=2, sticky="w", pady=6)
        if self.portal_shortcut is not None:
            self.portal_shortcut.add_controls(sheet)
        elif self.wallpaper_hotkey is not None:
            shortcut = self.wallpaper_hotkey.shortcut
            hotkey_controls = ttk.Frame(sheet)
            hotkey_controls.grid(row=3, columnspan=2, sticky="ew", pady=(8, 0))
            self.hotkey_label = ttk.Label(hotkey_controls)
            self.hotkey_label.grid(row=0, columnspan=3, sticky="w", pady=(0, 4))
            self.hotkey_modifier = ttk.Combobox(hotkey_controls, state="readonly", width=16)
            self.hotkey_modifier.grid(row=1, column=0, sticky="w")
            self.hotkey_key = ttk.Combobox(hotkey_controls, values=tuple(KEYS), state="readonly", width=5)
            self.hotkey_key.set(shortcut.key if shortcut else "")
            self.hotkey_key.grid(row=1, column=1, padx=6)
            self.hotkey_save = ttk.Button(hotkey_controls, command=self.save_wallpaper_hotkey)
            self.hotkey_save.grid(row=1, column=2, sticky="w")
        if sys.platform in ("linux", "win32"):
            self.pointer_option = tk.BooleanVar(dialog, value=self.follow_pointer)
            self.pointer_control = switch(sheet, self.switch_images, variable=self.pointer_option,
                                          command=self.change_monitor)
            self.pointer_control.grid(row=4, columnspan=2, sticky="w", pady=5)
        self.background_controls(sheet)
        self.catalog_button = ttk.Button(sheet, command=self.open_catalog)
        self.catalog_button.grid(row=6, columnspan=2, sticky="ew", pady=(8, 0))
        self.favorites_button = ttk.Button(sheet, command=self.open_favorites)
        self.favorites_button.grid(row=7, columnspan=2, sticky="ew", pady=(4, 0))
        self.exclusions_button = ttk.Button(sheet, command=self.open_exclusions)
        self.exclusions_button.grid(row=8, columnspan=2, sticky="ew", pady=(4, 0))
        self.settings_error = tk.StringVar(dialog)
        if self.hotkey_unavailable:
            self.settings_error.set(self.strings["hotkey_conflict"])
        ttk.Label(sheet, textvariable=self.settings_error, style="Hint.TLabel", wraplength=360).grid(
            row=9, columnspan=2, sticky="w", pady=(4, 0))
        self.about_button = ttk.Button(sheet, command=self.open_about, style="Quiet.TButton")
        self.about_button.grid(row=10, column=0, sticky="w")
        self.settings_close = ttk.Button(sheet, command=dialog.destroy)
        self.settings_close.grid(row=10, column=1, sticky="e")
        self.translate()
        self.update_controls()
        dialog.update_idletasks()
        if dialog.winfo_reqheight() > self.root.winfo_screenheight() - 90:
            for choice in self.background_choices.values():
                choice.configure(image="")
            self.background_hint.grid_remove()
        self.wait_dialog(dialog, self.root, self.settings_close)
        self.background_choices.clear()
        self.settings = None
        self.settings_button.focus_set()

    def wait_dialog(self, dialog, parent, focus):
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialog.wait_visibility()
        dialog.grab_set()
        focus.focus_set()
        parent.wait_window(dialog)

    def open_about(self):
        strings = self.strings
        dialog = tk.Toplevel(self.settings)
        dialog.title(strings["about_app"])
        dialog.transient(self.settings)
        dialog.resizable(False, False)
        sheet = ttk.Frame(dialog, padding=20)
        sheet.pack(fill="both", expand=True)
        emblem = ImageTk.PhotoImage(icon_image(round(36 * self.ui_scale)), master=dialog)
        ttk.Label(sheet, text=APP_NAME, image=emblem, compound="left",
                  style="Brand.TLabel").pack(anchor="w")
        byline = strings["about_details"].format(version=__version__, author="Vladimir Barabanov")
        ttk.Label(sheet, text=byline, style="Hint.TLabel").pack(anchor="w", pady=(4, 14))
        ttk.Label(sheet, text=strings["about_description"], justify="left",
                  wraplength=round(415 * self.ui_scale)).pack(anchor="w")
        actions = ttk.Frame(sheet)
        actions.pack(fill="x", pady=(16, 0))
        ttk.Button(actions, text="GitHub", command=lambda: webbrowser.open(REPOSITORY_URL),
                   style="Quiet.TButton").pack(side="left")
        close = ttk.Button(actions, text=strings["close"], command=dialog.destroy)
        close.pack(side="right")
        self.wait_dialog(dialog, self.settings, close)
        self.settings.grab_set()
        self.about_button.focus_set()

    def window_monitor(self):
        from .platforms.ubuntu.monitors import randr_monitors, window_monitor

        self.screens = list(randr_monitors())
        return window_monitor(self.root, self.follow_pointer, self.screens)

    def place_main_window(self):
        from .platforms.ubuntu.monitors import window_geometry

        monitor = self.window_monitor()
        self.preview_ratio = monitor[2] / monitor[3]
        width, height, x, y = window_geometry(monitor)
        self.root.minsize(min(width, 720), min(height, 420))
        target = f"{width}x{height}+{x}+{y}"
        self.root.geometry(target)

        def account_for_title_bar():
            if self.root.winfo_ismapped() and self.root.geometry() == target:
                top = self.root.winfo_rooty() - y
                if 0 < top < height // 4:
                    self.root.geometry(f"{width}x{height - top}+{x}+{y}")

        self.root.after(120, account_for_title_bar)

    def show_window(self):
        if sys.platform == "linux":
            self.root.attributes("-zoomed", False)
            self.place_main_window()
            self.refresh_text_scale()
        self.root.deiconify()
        self.queue_preload()
        self.root.lift()
        self.root.focus_set()

    def close_window(self):
        if self.tray is not None and self.tray.ready.is_set():
            self.release_preview()
            while len(self.upcoming) > int(self.auto):
                future, stop = self.upcoming.pop()
                stop.set()
                future.cancel()
            self.root.withdraw()
        else:
            self.quit()

    def quit(self):
        self.cancel_rotation()
        self.discard_preload()
        self.prefetch.shutdown(wait=False, cancel_futures=True)
        if self.wallpaper_hotkey is not None:
            self.wallpaper_hotkey.close()
        self.release_preview()
        self.root.destroy()

    def current_selection(self):
        return Selection(self.collection, self.keys, self.language)

    def collection_label(self):
        if not self.collection["records"]:
            return self.strings["no_catalog"]
        if not self.keys:
            return self.strings["choose_categories"]
        if not self.selection.available():
            return self.strings["unavailable_collection"]
        labels = self.collection["categories"]
        if self.keys == ("all",):
            return self.strings["whole_collection"]
        def label(key):
            return labels[key.split("/")[-1]][self.language]
        included = " · ".join(label(k) for k in self.keys if not k.startswith("!"))
        excluded = ", ".join(label(k) for k in self.keys if k.startswith("!"))
        return included + ("  ·  " + self.strings["except"].format(excluded) if excluded else "")

    def check_updates(self):
        if self.refreshing:
            return
        self.refreshing = True
        future = self.updater.submit(refresh, self.directory, self.collection.get("data_version"))

        def finish():
            if not future.done() or self.busy or self.root.grab_current() is not None:
                self.root.after(500, finish)
                return
            self.refreshing = False
            try:
                updated = future.result()
            except Exception:
                logger.warning("Catalog update failed, keeping saved collection", exc_info=True)
                if not self.collection["records"]:
                    self.show_status("no_catalog")
                return
            if updated:
                self.collection = load(self.directory)
                self.selection = self.current_selection()
                self.discard_preload()
                self.schedule_rotation()
                self.queue_preload()
                self.browse.configure(text=self.strings["categories"] + "…")
                self.selection_label.configure(text=self.collection_label())
                if not self.current:
                    self.navigate(1, automatic=self.auto)
                elif not self.selection.available():
                    self.show_status("unavailable_collection")

        self.root.after(500, finish)

    def poll_catalog(self):
        self.check_updates()
        self.root.after(15 * 60 * 1000, self.poll_catalog)

    def translate(self):
        self.browse.configure(text=self.strings["categories" if self.collection["records"] else "retry"] + "…")
        self.selection_label.configure(text=self.collection_label())
        self.exclude_button.configure(text=self.strings["exclude"])
        self.update_favorite_controls()
        self.excluded_link.configure(text=self.strings["excluded"])
        strings = self.strings
        self.settings_button.configure(text=strings["settings"] + "…")
        self.auto_button.configure(text=strings["pause" if self.auto else "resume"])
        self.update_countdown()
        self.on_desktop.configure(text=strings["on_desktop"])
        self.return_button.configure(text=strings["show_current"])
        self.source_button.configure(text=strings["source"])
        if self.settings is not None and self.settings.winfo_exists():
            self.settings.title(strings["settings"])
            self.language_label.configure(text=strings["language"])
            self.language_picker.set(LANGUAGES[self.language])
            self.language_picker.selection_clear()
            self.interval_label.configure(text=strings["interval"])
            self.background_label.configure(text=strings["background"])
            self.background_hint.configure(text=strings["background_hint"])
            for style, choice in self.background_choices.items():
                choice.configure(text=strings[style])
            self.catalog_button.configure(text=strings["categories"] + "…")
            if sys.platform in ("linux", "win32"):
                label = "card_pointer" if sys.platform == "win32" else "follow_pointer"
                self.pointer_control.configure(text=strings[label])
            self.update_excluded_count()
            self.about_button.configure(text=strings["about_app"] + "…")
            self.settings_close.configure(text=strings["close"])
            if self.startup_control is not None:
                label = "ubuntu_startup" if self.ubuntu_session is not None else (
                    "startup_settings" if self.system_startup_only else "startup")
                self.startup_control.configure(text=strings[label])
            if self.portal_shortcut is not None:
                self.portal_shortcut.refresh()
            elif self.wallpaper_hotkey is not None:
                choice = self.hotkey_modifier.current()
                self.hotkey_label.configure(text=strings["hotkey_label"])
                self.hotkey_modifier.configure(values=(strings["hotkey_off"], *MODIFIERS))
                if choice < 0:
                    shortcut = self.wallpaper_hotkey.shortcut
                    choice = tuple(MODIFIERS).index(shortcut.modifier) + 1 if shortcut else 0
                self.hotkey_modifier.current(choice)
                self.hotkey_save.configure(text=strings["hotkey_save"])
        self.buttons["previous"].configure(text=f"← {strings['previous']}")
        self.buttons["next"].configure(text=f"{strings['next']} →")
        self.buttons["apply"].configure(text=strings["apply"])
        self.preview_label.configure(text=strings["preview"])
        self.info_label.configure(text=strings["information"])
        self.outline_label.configure(text=strings["outline"])
        self.show_status(self.status)
        if self.tray is not None:
            self.tray.update()

    def show_status(self, key: str):
        if key == "all_excluded":
            self.excluded_link.pack(side="left", padx=5)
        else:
            self.excluded_link.pack_forget()
        self.status = key
        self.status_label.configure(text=STRINGS[self.language][key])

    def choose_language(self, _event):
        new_language = tuple(LANGUAGES)[self.language_picker.current()]
        try:
            save_language(self.directory, new_language)
        except sqlite3.Error:
            self.language_picker.set(LANGUAGES[self.language])
            self.settings_error.set(self.strings["language_error"])
            return
        self.language = new_language
        self.discard_preload()
        self.selection = self.current_selection()
        self.schedule_rotation()
        self.queue_preload()
        if self.current:
            self.write_article(self.article, self.current[0])
        self.settings_error.set("")
        self.translate()
        self.refresh_wallpaper_info()

    def update_countdown(self, _event=None):
        if self.countdown_job is not None:
            self.root.after_cancel(self.countdown_job)
            self.countdown_job = None
        text = self.strings["rotation_on" if self.auto else "rotation_off"]
        if self.auto and self.rotation and self.preview.winfo_viewable():
            remaining = max(0, ceil(self.rotation.deadline - monotonic()))
            minutes, seconds = divmod(remaining, 60)
            text = (self.strings["next_change"].format(f"{minutes:02}:{seconds:02}")
                    if remaining else self.strings["changing"])
            self.countdown_job = self.root.after(1000, self.update_countdown)
        self.rotation_label.configure(text=text)

    def show_applied(self):
        if not self.busy and self.applied_id is not None:
            self.navigate(0, show_id=self.applied_id)

    def update_indicator(self, _event=None):
        self.return_button.pack_forget()
        self.on_desktop.pack_forget()
        if self.busy and self.preview.winfo_viewable():
            if not self.loading_bar.winfo_manager():
                self.loading_bar.pack(side="right")
                self.loading_bar.start(60)
        else:
            self.loading_bar.stop()
            self.loading_bar.pack_forget()
            if self.applied_id is not None:
                if self.current and self.current[0]["id"] == self.applied_id:
                    self.on_desktop.pack(side="right")
                else:
                    self.return_button.pack(side="right")

    def update_controls(self):
        self.update_indicator()
        self.update_favorite_controls()
        if self.ubuntu_session is not None and self.tray is not None:
            self.tray.update()
        self.browse.state(["disabled"] if self.busy else ["!disabled"])
        if self.settings is not None and self.settings.winfo_exists():
            self.catalog_button.state(["disabled"] if self.busy else ["!disabled"])
        enabled = {"previous": self.cursor > 0, "next": True,
                   "apply": self.current is not None and self.photo is not None}
        self.exclude_button.state(["!disabled"] if self.current and not self.busy else ["disabled"])
        self.source_button.state(["!disabled"] if self.current is not None else ["disabled"])
        for key, button in self.buttons.items():
            button.state(["!disabled"] if enabled[key] and not self.busy else ["disabled"])

    def open_catalog(self):
        if not self.collection["records"]:
            self.check_updates()
            self.show_status("loading")
            return
        parent = self.settings or self.root
        try:
            dialog = choose_catalog(parent, self.strings, self.collection, self.language, self.keys, self.save_selection)
            self.wait_dialog(dialog, parent, dialog)
        finally:
            if self.settings is not None:
                self.settings.grab_set()

    def save_selection(self, chosen):
        if not chosen or not Selection(self.collection, chosen, self.language).available():
            return False
        try:
            self.preference("collection_keys", json.dumps(chosen))
        except sqlite3.Error:
            return False
        self.keys = chosen
        self.selection = self.current_selection()
        self.selection_label.configure(text=self.collection_label())
        self.discard_preload()
        self.schedule_rotation()
        self.clear_card()
        self.navigate(1)
        self.browsing = True
        return True

    def clear_card(self):
        self.ids.clear()
        self.cursor = -1
        self.current = None
        self.release_preview()
        self.article.configure(state="normal")
        self.article.delete("1.0", "end")
        self.article.configure(state="disabled")
        self.update_controls()

    def update_excluded_count(self):
        with closing(Library(self.directory)) as db:
            count = len(db.excluded())
        self.favorites_button.configure(text=f'{self.strings["favorites"]} ({len(self.favorite_ids)})')
        self.exclusions_button.configure(text=f'{self.strings["excluded"]} ({count})')

    def restore_image(self, item):
        with closing(Library(self.directory)) as db:
            db.restore(item)
        self.refresh_favorites()
        self.discard_preload()
        if self.current is None and not self.busy:
            self.navigate(1)
        return True

    def favorite_label(self, item):
        return self.strings["favorite_remove" if item in self.favorite_ids else "favorite_add"]

    def update_favorite_controls(self):
        item = self.current[0]["id"] if self.current else None
        self.favorite_button.configure(text=("♥  " if item in self.favorite_ids else "♡  ") + self.favorite_label(item))
        self.favorite_button.state(["!disabled"] if item is not None and not self.busy else ["disabled"])
        if self.info_favorite and self.info_favorite.winfo_exists():
            self.info_favorite.configure(text=self.favorite_label(self.info_item))

    def refresh_favorites(self):
        with closing(Library(self.directory)) as db:
            self.favorite_ids = {r["id"] for r in db.favorites()}
            applied = db.applied()
            self.applied_id = applied["id"] if applied and not applied["blocked"] else None
        self.discard_preload()
        self.queue_preload()
        self.update_indicator()
        self.update_favorite_controls()
        if self.tray:
            self.tray.update()

    def toggle_favorite(self, item):
        if item is None:
            return False
        with closing(Library(self.directory)) as db:
            db.set_favorite(item, item not in self.favorite_ids)
        self.refresh_favorites()
        return True

    def favorite_current(self):
        if self.current:
            self.toggle_favorite(self.current[0]["id"])

    def favorite_wallpaper(self):
        self.toggle_favorite(self.applied_id)

    def set_weight(self, weight):
        self.preference("favorite_weight", str(weight))
        self.discard_preload()
        self.queue_preload()

    def open_favorites(self):
        self.open_image_list(True)

    def open_exclusions(self):
        self.open_image_list(False)

    def open_image_list(self, favorites):
        parent = self.settings or self.root
        try:
            with closing(Library(self.directory)) as db:
                if favorites:
                    dialog = image_list(parent, self.strings, db.favorites(), db.cache, self.toggle_favorite,
                                        weight=db.favorite_weight(), change_weight=self.set_weight)
                else:
                    dialog = image_list(parent, self.strings, db.excluded(), db.cache, self.restore_image)
            self.wait_dialog(dialog, parent, dialog)
        finally:
            if self.settings is not None:
                self.settings.grab_set()
                self.update_excluded_count()

    def exclude_current(self):
        if self.current:
            self.exclude_image(self.current[0]["id"])

    def exclude_wallpaper(self):
        with closing(Library(self.directory)) as db:
            record = db.applied()
        if record:
            self.exclude_image(record["id"])
        else:
            self.show_wallpaper_info()

    def exclude_image(self, item):
        if self.busy:
            return
        with closing(Library(self.directory)) as db:
            if not db.block(item):
                self.open_exclusions()
                return
        self.discard_preload()
        self.schedule_rotation(reload_selection=True)
        notice = tk.Toplevel(self.root)
        notice.title(APP_NAME)
        frame = ttk.Frame(notice, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=self.strings["excluded_notice"]).pack(pady=(0, 10))
        def restore():
            self.restore_image(item)
            notice.destroy()

        undo = ttk.Button(frame, text=self.strings["undo"], command=restore)
        undo.pack(side="left")
        ttk.Button(frame, text=self.strings["close"], command=notice.destroy).pack(side="right")
        notice.after(8000, notice.destroy)
        self.wait_dialog(notice, self.root, undo)
        with closing(Library(self.directory)) as db:
            blocked = db.image(item)["blocked"]
        self.refresh_favorites()
        if blocked:
            if self.info_item == item and self.wallpaper_info and self.wallpaper_info.winfo_exists():
                self.wallpaper_info.destroy()
            if self.current and self.current[0]["id"] == item:
                self.clear_card()
                self.navigate(1)
            else:
                self.cursor -= self.ids[:self.cursor + 1].count(item)
                self.ids = [value for value in self.ids if value != item]
                self.update_controls()
        self.queue_preload()

    def discard_preload(self):
        if self.rotation is not None:
            self.rotation.offer(None, self.current[1] if self.current and self.browsing else None)
        if self.preload_job is not None:
            self.root.after_cancel(self.preload_job)
            self.preload_job = None
        for future, stop in self.upcoming:
            stop.set()
            future.cancel()
        self.upcoming.clear()

    def queue_preload(self):
        if self.preload_job is None and self.current and (self.auto or self.preview.winfo_viewable()):
            self.preload_job = self.root.after(150, self.warm_next)

    def warm_next(self):
        self.preload_job = None
        if self.busy or not self.current:
            return
        count = 2 if self.preview.winfo_viewable() else int(self.auto)
        while len(self.upcoming) < count:
            stop = Event()
            previous = self.upcoming[-1][0] if self.upcoming else None
            exclude = (self.applied_id, self.current[0]["id"])
            worker = self.prefetch if count > 1 else self.executor
            future = worker.submit(preload_next, self.directory, self.selection, exclude, stop, previous)
            self.upcoming.append((future, stop))
        self.offer_preload()

    def offer_preload(self):
        if self.rotation is not None:
            self.rotation.offer(self.upcoming[0][0] if self.upcoming else None,
                                self.current[1] if self.current and self.browsing else None)

    def next_wallpaper(self):
        self.navigate(1, apply_now=True)

    def navigate(self, direction: int, *, automatic: bool = False, apply_now: bool = False, show_id=None):
        if self.busy:
            return
        if automatic or apply_now:
            self.cancel_rotation()
        target = len(self.ids) if automatic or apply_now or show_id is not None else self.cursor + direction
        if target < 0:
            self.schedule_rotation()
            return
        if not self.collection["records"]:
            self.show_status("no_catalog")
            return
        if not self.keys or not self.selection.available():
            self.show_status("choose_categories" if not self.keys else "unavailable_collection")
            return
        selected_id = self.ids[target] if target < len(self.ids) else None
        if show_id is not None:
            selected_id = show_id
        exclude = self.current[0]["id"] if self.current else None
        preload = self.upcoming.pop(0)[0] if selected_id is None and self.upcoming else None
        if preload is None:
            self.discard_preload()
        self.browsing = not (automatic or apply_now or show_id is not None
                              or (self.current is None and selected_id == self.applied_id))
        if self.rotation is not None:
            self.rotation.offer(None, self.current[1] if self.current else None)
        self.busy = True
        self.update_controls()
        self.show_status("loading")
        future = self.executor.submit(load_card, self.directory, self.selection, selected_id, exclude, preload)

        def finish():
            if not future.done():
                self.root.after(100, finish)
                return
            try:
                self.current = future.result()
                self.release_preview()
                record, _ = self.current
                if selected_id is None or show_id is not None:
                    self.ids.append(record["id"])
                    self.cursor = len(self.ids) - 1
                else:
                    self.ids[target] = record["id"]
                    self.cursor = target
                self.write_article(self.article, record)
                self.schedule_preview()
                self.show_status("ready")
                if show_id is not None:
                    self.browsing = record["id"] != self.applied_id
                if apply_now or (automatic and self.auto):
                    self.apply(turn=record.get("turn"))
                self.offer_preload()
                self.queue_preload()
            except AllExcluded:
                self.show_status("all_excluded")
            except Exception:
                logger.exception("Could not load the image")
                self.show_status("load_error")
            finally:
                self.busy = False
                self.update_controls()
                self.schedule_rotation()

        self.root.after(100, finish)

    def cancel_rotation(self, *, keep_preview=False):
        if self.rotation_job is not None:
            self.root.after_cancel(self.rotation_job)
            self.rotation_job = None
        if self.rotation is not None:
            results = self.rotation.drain(cancel=True)
            self.rotation = None
            self.sync_rotation(results, keep_preview=keep_preview)

    def sync_rotation(self, results, *, keep_preview=False):
        if not results:
            return
        keep_preview = keep_preview or self.browsing or self.busy
        self.discard_preload()
        for card, _ in results:
            if card:
                if not self.browsing and not self.busy:
                    self.ids.append(card[0]["id"])
                self.applied_id = card[0]["id"]
                if not keep_preview:
                    self.current = card
                    self.cursor = len(self.ids) - 1
        if self.current and not keep_preview:
            self.release_preview()
            self.write_article(self.article, self.current[0])
            self.schedule_preview()
        if any(card for card, _ in results):
            self.refresh_wallpaper_info()
        status = results[-1][1]
        if status == "auto_error":
            self.pause_after_error()
        if not self.busy:
            self.show_status("ready" if keep_preview and status == "applied" else status)
        self.update_controls()
        if self.tray:
            self.tray.update()

    def poll_rotation(self):
        self.rotation_job = None
        results = self.rotation.drain()
        self.sync_rotation(results)
        if self.rotation is not None:
            if results and self.current and not self.busy:
                self.update_countdown()
                self.queue_preload()
            self.rotation_job = self.root.after(self.rotation.poll_delay(), self.poll_rotation)

    def rotation_seconds(self):
        return int(self.interval) * 60

    def schedule_rotation(self, *, reset=False, reload_selection=False):
        deadline = None
        if self.rotation is not None and self.auto and not reset:
            if self.rotation.selection is self.selection and not reload_selection:
                return
            deadline = self.rotation.deadline
        self.cancel_rotation()
        if self.auto and self.selection.available():
            self.rotation = Rotation(self.executor, self.directory, self.selection, self.applied_id,
                                     self.rotation_seconds(), load_card, self.apply_wallpaper, deadline=deadline)
            self.offer_preload()
            self.rotation_job = self.root.after(self.rotation.poll_delay(), self.poll_rotation)
        self.update_countdown()

    def rotate(self):
        if self.auto:
            self.navigate(1, automatic=True)

    def toggle_rotation(self):
        try:
            self.preference("rotation_enabled", "0" if self.auto else "1")
        except sqlite3.Error:
            self.show_status("preference_error")
            return
        self.auto = not self.auto
        self.translate()
        if self.auto:
            self.show_status("auto_on")
            if not self.busy:
                self.rotate()
        else:
            self.cancel_rotation()
            self.show_status("auto_off")

    def write_article(self, article, record):
        for work in self.collection["records"]:
            if (work["source"], work["record_id"]) == (record["source"], record["source_id"]):
                record = vars(as_image(work, self.language))
                break
        article.configure(state="normal")
        article.delete("1.0", "end")
        article.insert("end", record["title"] + "\n", "title")
        byline = "\n".join(record[key] for key in ("creator", "date") if record[key])
        if byline:
            article.insert("end", byline + "\n\n", "meta")
        if record["description"]:
            article.insert("end", record["description"] + "\n\n")
        if record["rights"]:
            article.insert("end", record["rights"], "rights")
        article.configure(state="disabled")
        article.yview_moveto(0)

    def bind_windows_hotkey(self, value):
        from .platforms.windows.hotkey import WallpaperHotkey

        self.wallpaper_hotkey = WallpaperHotkey(self.root, self.toggle_wallpaper_info)
        self.wallpaper_hotkey.change(Shortcut.parse(value))

    def toggle_wallpaper_info(self):
        dialog = self.wallpaper_info
        if dialog is not None and dialog.winfo_exists() and dialog.state() not in ("withdrawn", "iconic"):
            dialog.destroy()
            self.wallpaper_info = None
            return
        self.show_wallpaper_info()

    def show_wallpaper_info(self):
        strings = self.strings
        # Capture focus before destroying an old card or mapping a new window.
        if sys.platform == "win32":
            from .platforms.windows.monitors import foreground_work_area

            monitor = foreground_work_area(self.follow_pointer)
        else:
            monitor = self.window_monitor() if sys.platform == "linux" else None
            self.refresh_text_scale()
        library = Library(self.directory)
        try:
            record = library.applied()
        finally:
            library.close()
        if self.wallpaper_info is not None and self.wallpaper_info.winfo_exists():
            self.wallpaper_info.destroy()
        dialog = self.wallpaper_info = tk.Toplevel(self.root)
        dialog.title(strings["tray_about"])
        width, height = round(540 * self.ui_scale), round(390 * self.ui_scale)
        if sys.platform == "linux":
            # XWayland can scale the text independently of Tk's reported screen DPI.
            body = font.Font(root=dialog, font=self.article.cget("font"))
            width = max(round(680 * self.canvas_scale), 72 * body.measure("0"))
            height = max(round(460 * self.canvas_scale), 17 * body.metrics("linespace"))
        if monitor is not None:
            x, y, w, h = monitor
            width, height = min(width, round(.85 * w)), min(height, round(.8 * h))
            dialog.withdraw()
        else:
            dialog.geometry(f"{width}x{height}")
        frame = ttk.Frame(dialog, padding=16)
        self.info_favorite = ttk.Button(frame, style="Quiet.TButton",
                                        command=lambda: self.toggle_favorite(self.info_item))
        self.info_exclude = ttk.Button(frame, style="Quiet.TButton",
                                       command=lambda: self.exclude_image(self.info_item))
        self.info_source = ttk.Button(frame, style="Quiet.TButton",
                                      command=lambda: webbrowser.open(self.info_url))
        self.info_body = ttk.Frame(frame)
        self.info_body.pack(fill="both", expand=True)
        article = self.info_article = self.make_article(self.info_body)
        self.render_wallpaper_info(record)
        if sys.platform == "linux" and record is not None and monitor is not None:
            # Lay out the wrapped text at its final width before showing the window.
            frame.place(width=width, height=height)
            frame.update_idletasks()
            pixels = int(article.tk.call(article, "count", "-update", "-ypixels", "1.0", "end"))
            inset = sum(article.winfo_pixels(article[key]) for key in ("pady", "bd", "highlightthickness"))
            needed = height - article.winfo_height() + pixels + 2 * inset
            height = min(round(.8 * h), max(height, needed))
            frame.place_forget()
        frame.pack(fill="both", expand=True)
        if monitor is not None:
            dialog.geometry(f"{width}x{height}+{x + (w - width) // 2}+{y + (h - height) // 2}")
            dialog.deiconify()
        if sys.platform == "win32":
            self.track_card_display(dialog, frame, article)
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.lift()
        dialog.focus_force()

    def track_card_display(self, dialog, frame, article):
        from .platforms.windows.monitors import card_display, card_geometry

        # Tk scaling is shared by all windows. Use pixel fonts local to this card.
        family, serif = self.article_fonts
        previous = None

        def resize():
            nonlocal previous
            if not dialog.winfo_exists() or dialog.state() != "normal" or not dialog.winfo_ismapped():
                return
            display = card_display(dialog.winfo_id())
            if not display or previous == display:
                return
            area, dpi = display
            position = (dialog.winfo_x(), dialog.winfo_y()) if previous else None
            previous = display
            scale = dpi / 96

            def pixels(points):
                return -round(points * dpi / 72)

            frame.configure(padding=round(11 * scale))
            article.configure(font=(family, pixels(11)), padx=round(22 * scale),
                              pady=round(18 * scale), spacing1=round(scale), spacing3=round(3 * scale))
            article.tag_configure("title", font=(serif, pixels(21)), spacing3=round(8 * scale))
            article.tag_configure("rights", font=(family, pixels(9)))
            style = "Info.Quiet.TButton"
            self.style.configure(style, font=(family, pixels(10)),
                                 padding=(round(7 * scale), round(4 * scale)))
            for button in (self.info_favorite, self.info_exclude, self.info_source):
                button.configure(style=style)
            dialog.geometry(card_geometry(area, dpi, position))

        def schedule(event):
            if event.widget is dialog:
                # Let Windows finish adjusting the non-client frame first.
                self.root.after_idle(resize)

        dialog.bind("<Configure>", schedule, add=True)
        dialog.bind("<Map>", schedule, add=True)
        self.root.after_idle(resize)

    def refresh_wallpaper_info(self):
        if self.wallpaper_info is None or not self.wallpaper_info.winfo_exists():
            return
        # The preview may be several steps ahead of the actual desktop.
        with closing(Library(self.directory)) as db:
            self.render_wallpaper_info(db.applied())

    def render_wallpaper_info(self, record):
        strings = self.strings
        self.wallpaper_info.title(strings["tray_about"])
        self.info_item = record["id"] if record is not None else None
        self.info_url = record["page_url"] if record is not None else None
        for button in (self.info_favorite, self.info_exclude, self.info_source):
            button.pack_forget()
        if record is None:
            self.info_article.configure(state="normal")
            self.info_article.delete("1.0", "end")
            self.info_article.insert("end", strings["no_applied_wallpaper"])
            self.info_article.configure(state="disabled")
            return
        if not record["blocked"]:
            self.info_favorite.configure(text=self.favorite_label(self.info_item))
            self.info_exclude.configure(text=strings["exclude"])
            for button in (self.info_favorite, self.info_exclude):
                button.pack(before=self.info_body, side="bottom", anchor="w")
        if self.info_url:
            self.info_source.configure(text=strings["source"])
            self.info_source.pack(before=self.info_body, side="bottom", anchor="e", pady=(8, 0))
        self.write_article(self.info_article, record)

    def cancel_preview(self):
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
            self.preview_job = None
        if self.preview_future is not None:
            self.preview_future.cancel()
            self.preview_future = None

    def release_preview(self, _event=None):
        self.cancel_preview()
        self.preview.delete("all")
        self.photo = None
        self.buttons["apply"].state(["disabled"])

    def schedule_preview(self, _event=None):
        self.cancel_preview()
        if self.current and self.preview.winfo_viewable():
            self.preview_job = self.root.after(75, self.draw_preview)

    def draw_preview(self):
        self.preview_job = None
        if not self.current or not self.preview.winfo_viewable():
            return
        width, height = self.preview.winfo_width(), self.preview.winfo_height()
        margin = round(15 * self.ui_scale)
        bounds = (width - 2 * margin, height - 2 * margin)
        if min(bounds) < 2:
            return
        ratio = self.preview_ratio or self.root.winfo_screenwidth() / self.root.winfo_screenheight()
        frame_width = min(bounds[0], max(1, round(bounds[1] * ratio)))
        frame_height = max(1, round(frame_width / ratio))
        frame = (frame_width, frame_height)
        self.preview_future = self.preview_worker.submit(fit_preview, self.current[1], frame, self.background_style)
        self.preview_job = self.root.after(25, self.finish_preview, width, height, frame)

    def finish_preview(self, width, height, frame):
        self.preview_job = None
        if not self.preview.winfo_viewable():
            self.release_preview()
            return
        if not self.preview_future.done():
            self.preview_job = self.root.after(25, self.finish_preview, width, height, frame)
            return
        future, self.preview_future = self.preview_future, None
        frame_width, frame_height = frame
        try:
            self.photo = ImageTk.PhotoImage(future.result())
        except (OSError, ValueError, Image.DecompressionBombError):
            self.release_preview()
            self.show_status("load_error")
            logger.exception("Could not draw preview")
            return
        self.preview.delete("all")
        self.preview.create_image(width // 2, height // 2, image=self.photo)
        left, top = (width - frame_width) // 2, (height - frame_height) // 2
        self.preview.create_rectangle(left - 1, top - 1, left + frame_width, top + frame_height,
                                      outline=OUTLINE, dash=(3, 3))
        if not self.busy:
            self.buttons["apply"].state(["!disabled"])

    def apply_current(self):
        if self.busy or not self.current or self.photo is None:
            return
        self.cancel_rotation(keep_preview=True)
        self.browsing = False
        self.apply()
        self.schedule_rotation()

    def pause_after_error(self):
        self.auto = False
        self.cancel_rotation()
        try:
            self.preference("rotation_enabled", "0")
        except sqlite3.Error:
            logger.exception("Could not save paused rotation state")
        self.translate()

    def apply_wallpaper(self, path):
        set_wallpaper(path, self.background_style)

    def apply(self, *, turn=None):
        record, path = self.current
        try:
            self.apply_wallpaper(path)
            library = Library(self.directory)
            try:
                library.mark_applied(record["id"], turn=turn)
            finally:
                library.close()
        except (OSError, NotImplementedError, sqlite3.Error):
            logger.exception("Could not set the wallpaper")
            if self.auto:
                self.pause_after_error()
                self.show_status("auto_error")
            else:
                self.show_status("apply_error")
        else:
            self.applied_id = record["id"]
            self.refresh_wallpaper_info()
            self.update_indicator()
            if self.tray:
                self.tray.update()
            self.show_status("applied")

    def open_source(self):
        webbrowser.open(self.current[0]["page_url"])


def save_language(directory: Path, language: str):
    library = Library(directory)
    try:
        library.set_preference("language", language)
    finally:
        library.close()


def run(directory: Path, language: str | None = None, image_id: int | None = None,
        *, startup: bool = False):
    if os.name != "nt":
        from .platforms.ubuntu import is_gnome

        app = None
        if sys.platform == "linux" and is_gnome():
            try:
                from .platforms.ubuntu.session import register
                app = register(directory, startup)
                if app is None:
                    return
            except (ImportError, OSError):
                logger.warning("Ubuntu session integration unavailable", exc_info=True)
        run_window(directory, language, image_id, startup=startup, ubuntu_session=app)
        return

    from .platforms.windows.session import single_instance

    with single_instance(directory) as acquired:
        if acquired:
            if getattr(sys, "frozen", False) and image_id is None and language is None:
                from .platforms.windows.gallery import run as run_gallery

                run_gallery(directory, startup)
                return
            run_window(directory, language, image_id, startup=startup)
        elif not startup:
            messagebox.showinfo(APP_NAME, f"{APP_NAME} is already running. Open it from the tray.")


def new_install(directory, startup):
    # Older profiles have no first-run marker. The database predates this feature.
    return (not startup and directory.resolve() == data_directory().resolve()
            and not (directory / "atlas.sqlite3").exists())


def enable_first_login(directory, *, ubuntu_session):
    """Only installed apps may opt in on first interactive use of a new profile."""
    if os.name == "nt":
        from .platforms.windows.startup import is_packaged, packaged_startup

        if is_packaged():
            packaged_startup(True)
    elif ubuntu_session is not None:
        from .platforms.ubuntu.startup import entry_path, is_snap, set_startup

        if is_snap() and not entry_path(directory).exists():
            set_startup(directory, True)


def run_window(directory: Path, language: str | None, image_id: int | None, *, startup: bool, ubuntu_session=None):
    if sys.platform == "linux":
        from .platforms.ubuntu.identity import set_process_name

        set_process_name()
    directory.mkdir(parents=True, exist_ok=True)
    if sys.stderr is None:
        logging.basicConfig(filename=directory / "atlas.log", encoding="utf-8", level=logging.WARNING)
    dpi = None
    if os.name == "nt":
        from .platforms.windows.session import enable_dpi, set_app_identity

        dpi = enable_dpi()
        set_app_identity()
    fresh = new_install(directory, startup)
    library = Library(directory)
    try:
        saved = library.preference("language")
        auto = library.preference("rotation_enabled") == "1"
        interval = library.preference("rotation_interval")
        hotkey = library.preference("wallpaper_hotkey")
        if language is not None:
            library.set_preference("language", language)
    finally:
        library.close()
    root = tk.Tk()
    set_window_icon(root)
    if startup and (os.name == "nt" or ubuntu_session is not None):
        root.withdraw()
    if dpi:
        root.tk.call("tk", "scaling", dpi / 72)
    desktop = Desktop(root, directory, language or (saved if saved in LANGUAGES else "en"), image_id,
                      auto=auto, interval=interval if interval in INTERVALS else "10")
    desktop.updater = ThreadPoolExecutor(max_workers=1)
    root.after(12000 if desktop.collection["records"] else 0, desktop.poll_catalog)
    root.protocol("WM_DELETE_WINDOW", desktop.close_window)
    if os.name == "nt":
        try:
            desktop.bind_windows_hotkey(hotkey)
        except OSError:
            desktop.hotkey_unavailable = True
            logger.exception("Could not register the wallpaper shortcut")
        try:
            from .platforms.windows.tray import WindowsTray
            desktop.tray = WindowsTray(desktop)
            if startup:
                root.after(3500, lambda: None if desktop.tray.ready.is_set() else desktop.show_window())
        except (ImportError, OSError):
            logger.exception("Could not start the Windows tray icon")
            if startup:
                desktop.show_window()
        from .platforms.windows.workspaces import WorkspaceWatcher

        WorkspaceWatcher(desktop)
    elif ubuntu_session is not None:
        from .platforms.ubuntu.session import attach

        attach(ubuntu_session, desktop, startup)
    if fresh:
        try:
            enable_first_login(directory, ubuntu_session=ubuntu_session)
        except OSError:
            logger.exception("Could not enable background launch")
    try:
        root.mainloop()
    finally:
        if desktop.portal_shortcut is not None:
            desktop.portal_shortcut.close()
        if desktop.wallpaper_hotkey is not None:
            desktop.wallpaper_hotkey.close()
        if desktop.tray is not None:
            desktop.tray.stop()
        if desktop.rotation is not None:
            desktop.rotation.drain(cancel=True)
        desktop.prefetch.shutdown(wait=False, cancel_futures=True)
        desktop.preview_worker.shutdown(wait=False, cancel_futures=True)
        desktop.executor.shutdown(wait=False, cancel_futures=True)
        desktop.updater.shutdown(wait=False, cancel_futures=True)

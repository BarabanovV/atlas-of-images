from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import webbrowser

from PIL import Image, ImageTk

from .library import Library
from .platform_wallpaper import set_wallpaper
from .sources import museum_images, space_images


def load_card(directory: Path, source: str, selected_id: int | None):
    library = Library(directory)
    try:
        if selected_id is None:
            if not library.candidates(source):
                records = museum_images("landscape", 12) if source == "cma" else space_images(12)
                library.import_records(records)
            row, path = library.prepare_next(source)
            library.select(row["id"])
        else:
            row = library.image(selected_id)
            if row is None:
                raise ValueError("This image is missing from the catalog.")
            path = library.prepare(row)
        library.trim_cache(protected=path)
        with Image.open(path) as image:
            image.thumbnail((480, 430))
            return dict(row), path, image.copy()
    finally:
        library.close()


def run(directory: Path):
    root = tk.Tk()
    root.title("Wallpaper Atlas")
    root.geometry("1000x620")
    root.minsize(760, 500)
    executor = ThreadPoolExecutor(max_workers=1)
    sources = {"Painting": "cma", "Space": "apod"}
    source = tk.StringVar(value="Painting")
    status = tk.StringVar(value="Choose a source and click Next.")
    current: dict = {}
    shown_ids: list[int] = []
    cursor = -1

    controls = ttk.Frame(root, padding=12)
    controls.pack(fill="x")
    picker = ttk.Combobox(controls, textvariable=source, values=list(sources), state="readonly", width=14)
    picker.pack(side="left", padx=(0, 8))
    ttk.Label(root, textvariable=status, padding=(12, 4)).pack(side="bottom", fill="x")
    body = ttk.Panedwindow(root, orient="horizontal")
    body.pack(fill="both", expand=True, padx=12, pady=(0, 4))
    preview = ttk.Label(body, anchor="center", text="Wallpaper preview")
    panel = ttk.Frame(body, padding=12)
    body.add(preview, weight=1)
    body.add(panel, weight=1)
    article = tk.Text(panel, wrap="word", state="disabled", width=42, padx=8, pady=8)
    scrollbar = ttk.Scrollbar(panel, orient="vertical", command=article.yview)
    article.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    article.pack(side="left", fill="both", expand=True)
    article.tag_configure("title", font=("TkDefaultFont", 17, "bold"), spacing3=12)

    def update_controls(busy=False):
        picker.configure(state="disabled" if busy else "readonly")
        next_button.state(["disabled"] if busy else ["!disabled"])
        previous.state(["!disabled"] if not busy and cursor > 0 else ["disabled"])
        for button in (apply_button, source_button):
            button.state(["!disabled"] if not busy and current else ["disabled"])

    def navigate(direction: int):
        if next_button.instate(["disabled"]):
            return
        target = cursor + direction
        if target < 0:
            return
        selected_id = shown_ids[target] if target < len(shown_ids) else None
        update_controls(busy=True)
        status.set("Loading image and information…")
        future = executor.submit(load_card, directory, sources[source.get()], selected_id)

        def finish():
            nonlocal cursor
            if not future.done():
                root.after(100, finish)
                return
            try:
                record, path, image = future.result()
                if selected_id is None:
                    shown_ids.append(record["id"])
                cursor = target
                current.update(record=record, path=path)
                photo = ImageTk.PhotoImage(image)
                preview.configure(image=photo, text="")
                preview.image = photo
                article.configure(state="normal")
                article.delete("1.0", "end")
                article.insert("end", record["title"] + "\n", "title")
                for key in ("creator", "date", "description", "rights"):
                    if record[key]:
                        article.insert("end", record[key] + "\n\n")
                article.configure(state="disabled")
                status.set("Preview ready.")
            except Exception as error:
                status.set(str(error))
            finally:
                update_controls()

        root.after(100, finish)

    def apply():
        try:
            set_wallpaper(current["path"])
            library = Library(directory)
            try:
                library.mark_applied(current["record"]["id"])
            finally:
                library.close()
        except (OSError, NotImplementedError) as error:
            status.set(str(error))
        else:
            status.set("Wallpaper set.")

    def choose_source(_event):
        nonlocal cursor
        shown_ids.clear()
        cursor = -1
        navigate(1)

    previous = ttk.Button(controls, text="Previous", command=lambda: navigate(-1))
    next_button = ttk.Button(controls, text="Next", command=lambda: navigate(1))
    apply_button = ttk.Button(controls, text="Set wallpaper", command=apply)
    source_button = ttk.Button(controls, text="Open source", command=lambda: webbrowser.open(
        current["record"]["page_url"]))
    for button in (previous, next_button, apply_button, source_button):
        button.pack(side="left", padx=4)
    picker.bind("<<ComboboxSelected>>", choose_source)
    picker.bind("<<ComboboxSelected>>", lambda _: picker.selection_clear(), add="+")
    root.bind("<Alt-Left>", lambda _: navigate(-1))
    root.bind("<Alt-Right>", lambda _: navigate(1))
    update_controls()
    root.after_idle(lambda: navigate(1))
    try:
        root.mainloop()
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

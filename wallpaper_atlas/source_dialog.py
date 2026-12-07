import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from .collection import category_groups, matches


def section_icon(domain, size):
    image = Image.new("RGBA", (96, 64), "#622D3B")
    draw = ImageDraw.Draw(image)
    if domain == "painting":
        draw.ellipse((62, 8, 80, 26), fill="#F2CA85")
        draw.polygon([(0, 56), (32, 16), (76, 64), (0, 64)], fill="#C3846F")
        draw.polygon([(16, 64), (66, 30), (96, 50), (96, 64)], fill="#F5DABE")
    elif domain == "space":
        draw.ellipse((29, 13, 67, 51), fill="#F2CA85")
        draw.arc((6, 21, 90, 43), 340, 200, fill="white", width=4)
        for x, y in ((12, 10), (82, 51), (72, 7)):
            draw.ellipse((x, y, x + 4, y + 4), fill="white")
    else:
        for x in (12, 39, 66):
            draw.rectangle((x, 14, x + 17, 50), fill="#F5DABE")
    return ImageTk.PhotoImage(image.resize((size * 3 // 2, size), Image.Resampling.LANCZOS))


def scroll_area(dialog, parent, width, height):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)
    canvas = tk.Canvas(frame, width=width, height=height, highlightthickness=0,
                       background=ttk.Style(parent).lookup(".", "background"))
    bar = ttk.Scrollbar(frame, command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    canvas.pack(fill="both", expand=True)
    body = ttk.Frame(canvas)
    item = canvas.create_window(0, 0, window=body, anchor="nw")
    body.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
    for event, delta in (("<Button-4>", -1), ("<Button-5>", 1), ("<MouseWheel>", 0)):
        dialog.bind(event, lambda e, d=delta: canvas.yview_scroll(d or (-1 if e.delta > 0 else 1), "units"))
    return body


def choose_catalog(parent, strings, data, language, keys, on_save):
    dialog = tk.Toplevel(parent)
    dialog.title(strings["categories"])
    dialog.transient(parent)
    labels = data["categories"]
    groups = category_groups(data)
    scale = max(1, dialog.winfo_fpixels("1i") / 96)
    sheet = ttk.Frame(dialog, padding=16)
    sheet.pack(fill="both", expand=True)
    actions = ttk.Frame(sheet)
    actions.pack(side="bottom", fill="x", pady=(12, 0))
    note = ttk.Label(actions, style="Hint.TLabel", wraplength=round(280 * scale))
    note.pack(side="left")
    summary = ttk.Label(sheet, style="Section.TLabel")
    summary.pack(anchor="w", padx=3, pady=(0, 8))
    body = scroll_area(dialog, sheet, min(round(640 * scale), int(dialog.winfo_screenwidth() * .8)),
                       min(round(620 * scale), int(dialog.winfo_screenheight() * .68)))
    chosen = set(keys)
    tiles = {}
    sections = {}
    for domain, terms in groups.items():
        for term in terms:
            if term in keys:
                chosen.discard(term)
                chosen.add(f"{domain}/{term}")
    valid = {"all", *groups, *(f"{d}/{t}" for d in groups for t in groups[d])}
    if not chosen <= valid:
        note.configure(text=strings["unavailable_collection"])
        chosen.intersection_update(valid)
    elif not keys:
        note.configure(text=strings["choose_categories"])

    def paint():
        total = sum(any(matches(row, k) for k in chosen) for row in data["records"])
        summary.configure(text=f'{strings["selected"]}   {total} / {len(data["records"])}')
        for key, (button, label) in tiles.items():
            active = key in chosen
            button.configure(text=("✓  " if active else "") + label,
                             bg="#622D3B" if active else "#FFFCF6",
                             fg="white" if active else "#272320")
        for domain, (header, panel) in sections.items():
            count = sum(k.startswith(domain + "/") for k in chosen)
            arrow = "▾" if panel.winfo_manager() else "▸"
            title = labels[domain][language]
            header.configure(text=f"   {arrow}   {title}" + (f"   ·   {count}" if count else ""))

    def select(key):
        note.configure(text="")
        if key in chosen:
            chosen.remove(key)
        elif key == "all":
            chosen.clear()
            chosen.add(key)
        else:
            chosen.discard("all")
            if key in groups:
                chosen.difference_update([k for k in chosen if k.startswith(key + "/")])
            else:
                chosen.discard(key.split("/")[0])
            chosen.add(key)
        paint()

    def tile(frame, key, label):
        count = sum(matches(record, key) for record in data["records"])
        button = tk.Button(frame, anchor="w", relief="flat", borderwidth=0, padx=12, pady=10,
                           highlightthickness=1, highlightbackground="#D8CBB8", highlightcolor="#622D3B",
                           activebackground="#E8D8CB", activeforeground="#272320",
                           command=lambda: select(key))
        tiles[key] = button, f"{label}   ·   {count}"
        return button

    def toggle(domain):
        panel = sections[domain][1]
        if panel.winfo_manager():
            panel.pack_forget()
        else:
            panel.pack(fill="x", padx=(12, 0))
        paint()

    tile(body, "all", labels["all"][language]).pack(fill="x", padx=3, pady=3)
    for domain, terms in groups.items():
        section = ttk.Frame(body)
        section.pack(fill="x", pady=(8, 0))
        icon = section_icon(domain, round(24 * scale))
        header = ttk.Button(section, image=icon, compound="left", command=lambda d=domain: toggle(d))
        header.icon = icon
        header.pack(fill="x", padx=3, pady=3)
        panel = ttk.Frame(section)
        sections[domain] = header, panel
        panel.columnconfigure((0, 1), weight=1, uniform="tiles")
        for index, term in enumerate((domain, *terms)):
            key = domain if term == domain else f"{domain}/{term}"
            title = labels[term][language]
            if term == domain:
                title = {"painting": strings["all_paintings"], "space": strings["all_space"]}.get(
                    domain, f'{labels["all"][language]} · {title}')
            button = tile(panel, key, title)
            button.grid(row=(index + 1) // 2, column=0 if not index else (index - 1) % 2,
                        columnspan=1 if index else 2, sticky="nsew", padx=3, pady=3)
            button.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(60, e.width - 32)))
        if len(groups) <= 2 or any(k.partition("/")[0] == domain for k in chosen):
            panel.pack(fill="x", padx=(12, 0))

    def save():
        if not chosen:
            note.configure(text=strings["empty_categories"])
        elif on_save(tuple(k for k in tiles if k in chosen)):
            dialog.destroy()
        else:
            note.configure(text=strings["preference_error"])

    paint()
    accept = ttk.Button(actions, text=strings["save_selection"], style="Accent.TButton", command=save)
    accept.pack(side="right")
    ttk.Button(actions, text=strings["cancel"], command=dialog.destroy).pack(side="right", padx=6)
    return dialog


def exclusion_list(parent, strings, records, cache, restore):
    dialog = tk.Toplevel(parent)
    dialog.transient(parent)
    dialog.title(strings["excluded"])
    sheet = ttk.Frame(dialog, padding=16)
    sheet.pack(fill="both", expand=True)
    count = ttk.Label(sheet, style="Section.TLabel")
    count.pack(anchor="w", pady=(0, 8))
    ttk.Button(sheet, text=strings["close"], command=dialog.destroy).pack(side="bottom", anchor="e", pady=(8, 0))
    body = scroll_area(dialog, sheet, min(620, int(dialog.winfo_screenwidth() * .8)),
                       min(420, int(dialog.winfo_screenheight() * .6)))

    def update():
        count.configure(text=f'{strings["excluded"]}  ·  {len(body.winfo_children())}')

    def recover(frame, item):
        if restore(item):
            frame.destroy()
            update()

    for record in records:
        row = ttk.Frame(body, padding=(0, 5))
        row.pack(fill="x")
        item = record["id"]
        try:
            with Image.open(cache / f"{item}.jpg") as image:
                image.draft("RGB", (72, 54))
                image.thumbnail((72, 54))
                row.photo = ImageTk.PhotoImage(image)
                ttk.Label(row, image=row.photo).pack(side="left", padx=(0, 10))
        except (OSError, ValueError, Image.DecompressionBombError):
            pass
        ttk.Button(row, text=strings["restore"], command=lambda r=row, i=item: recover(r, i)).pack(side="right")
        title = record["title"] + "\n" + (record["creator"] or record["source"])
        ttk.Label(row, text=title, wraplength=330).pack(side="left", fill="x", expand=True)
    update()
    return dialog

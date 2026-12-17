import tkinter as tk
from tkinter import font as tkfont, ttk

from .widgets import switch, switch_style

from PIL import Image, ImageDraw, ImageTk

from .collection import category_groups, selected


def section_icon(domain, size):
    image = Image.new("RGBA", (96, 64), "#622D3B")
    draw = ImageDraw.Draw(image)
    if domain == "painting":
        draw.ellipse((62, 8, 80, 26), fill="#F2CA85")
        draw.polygon([(0, 56), (32, 16), (76, 64), (0, 64)], fill="#C3846F")
        draw.polygon([(16, 64), (66, 30), (96, 50), (96, 64)], fill="#F5DABE")
    elif domain == "photography":
        draw.rounded_rectangle((13, 16, 83, 55), 7, fill="#F5DABE")
        draw.rectangle((30, 9, 54, 18), fill="#F5DABE")
        draw.ellipse((34, 20, 62, 48), fill="#622D3B")
        draw.ellipse((40, 26, 56, 42), fill="#F2CA85")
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
    def scroll(first, last):
        bar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            bar.pack_forget()
        elif not bar.winfo_manager():
            bar.pack(side="right", fill="y", before=canvas)

    canvas.configure(yscrollcommand=scroll)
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
    style = ttk.Style(dialog)
    face = style.lookup(".", "font") or "TkDefaultFont"
    font = tkfont.Font(root=dialog, font=face)
    scale = max(1, font.metrics("linespace") / 17)
    pad = round(12 * scale)
    accent, ink, surface = "#622D3B", "#272320", "#FFFCF6"
    bold = font.copy()
    bold.configure(weight="bold")
    dialog.fonts = (font, bold)
    switches = switch_style(dialog, scale * .86)
    dialog.switches = switches
    sheet = ttk.Frame(dialog, padding=pad)
    sheet.pack(fill="both", expand=True)
    actions = ttk.Frame(sheet)
    actions.pack(side="bottom", fill="x", pady=(pad, 0))
    summary = ttk.Label(actions, style="Hint.TLabel")
    summary.pack(side="left")
    note = ttk.Label(sheet, style="Hint.TLabel")
    chosen = set(keys)
    valid = {"all", *groups}
    for domain, terms in groups.items():
        for term in terms:
            key = f"{domain}/{term}"
            valid.update((key, "!" + key))
            if term in keys:
                chosen.discard(term)
                chosen.add(key)
    if not chosen <= valid or not keys:
        note.configure(text=strings["unavailable_collection" if keys else "choose_categories"])
        note.pack(anchor="w", pady=(0, pad))
        chosen.intersection_update(valid)

    toolbar = ttk.Frame(sheet)
    toolbar.pack(fill="x", pady=(0, pad))
    everything = tk.BooleanVar(dialog)
    all_button = switch(toolbar, switches, variable=everything, text=strings["whole_collection"])
    all_button.pack(side="left")
    width = min(round(600 * scale), int(dialog.winfo_screenwidth() * .85))
    limit = int(dialog.winfo_screenheight() * .65)
    body = scroll_area(dialog, sheet, width, limit)
    flags, panels = {}, {}
    slots = []

    def layout(event=None):
        columns = 2 if (event.width if event else width) >= round(490 * scale) else 1
        for col in range(2):
            body.columnconfigure(col, weight=int(col < columns), uniform="group" if col < columns else "")
        for i, section in enumerate(slots):
            gap = pad // 2 if columns == 2 else 0
            section.grid(row=i // columns, column=i % columns, sticky="new", pady=(0, 3),
                         padx=(gap if i % columns else 0, 0 if i % columns else gap))

    if "all" in chosen:
        chosen = set(groups)

    def children(domain):
        return {f"{domain}/{term}" for term in groups[domain]}

    def enabled(key):
        domain = key.partition("/")[0]
        return key in chosen or (domain in chosen and "!" + key not in chosen)

    def heading(domain):
        panel, header = panels[domain]
        arrow = "▾" if panel.winfo_manager() else "▸"
        terms = children(domain)
        count = sum(map(enabled, terms))
        suffix = f"  ·  {count}/{len(terms)}" if 0 < count < len(terms) else ""
        header.configure(text=f"{arrow}   {labels[domain][language]}{suffix}")

    def paint():
        for domain in groups:
            terms = children(domain)
            if terms and all(map(enabled, terms)):
                chosen.difference_update(terms)
                chosen.add(domain)
            flags[domain].set(domain in chosen or bool(terms & chosen))
            for key in terms:
                flags[key].set(enabled(key))
            heading(domain)
        everything.set(bool(groups) and chosen == set(groups))
        total = sum(selected(row, chosen) for row in data["records"])
        summary.configure(text=f'{strings["selected"]}   {total} / {len(data["records"])}')
        accept.state(["!disabled"] if total else ["disabled"])

    def select(key):
        note.pack_forget()
        domain, _, term = key.partition("/")
        if key == "all":
            chosen.clear()
            if everything.get():
                chosen.update(groups)
        elif not term:
            chosen.difference_update(children(domain))
            chosen.difference_update("!" + k for k in children(domain))
            if flags[key].get():
                chosen.add(domain)
            else:
                chosen.discard(domain)
        elif domain in chosen:
            if flags[key].get():
                chosen.discard("!" + key)
            else:
                chosen.add("!" + key)
                if not any(map(enabled, children(domain))):
                    chosen.remove(domain)
                    chosen.difference_update("!" + k for k in children(domain))
        elif flags[key].get():
            chosen.add(key)
        else:
            chosen.discard(key)
        paint()

    def toggle(domain):
        panel, header = panels[domain]
        if panel.winfo_manager():
            panel.pack_forget()
        else:
            panel.pack(fill="x")
        heading(domain)

    all_button.configure(command=lambda: select("all"))
    style.configure("Row.Switch.TCheckbutton", background=surface, padding=(0, 0))
    style.map("Row.Switch.TCheckbutton", background=[("active", surface)])
    for domain, terms in groups.items():
        section = tk.Frame(body, bg=surface)
        slots.append(section)
        panel = tk.Frame(section, bg=surface)
        thematic = set(data.get("thematic_collections", {}).get(domain, ()))
        collections = [term for term in terms if term in thematic]
        regular = [term for term in terms if term not in thematic]
        for term in (None, *regular, *collections):
            if collections and term == collections[0]:
                tk.Frame(panel, height=1, bg="#EDE6DC").pack(fill="x", padx=pad, pady=pad // 2)
                tk.Label(panel, text=strings["thematic_collections"], bg=surface, fg=accent,
                         font=bold, anchor="w", padx=0).pack(fill="x", padx=pad, pady=(0, pad // 4))
            key = domain if term is None else f"{domain}/{term}"
            row = tk.Frame(section if not term else panel, background=surface)
            row.pack(fill="x", padx=pad, pady=round((8 if not term else 5) * scale))
            flags[key] = tk.BooleanVar(dialog)
            control = switch(row, switches, variable=flags[key], command=lambda k=key: select(k))
            control.configure(style="Row.Switch.TCheckbutton", cursor="hand2")
            control.pack(side="right", padx=(6, 0))
            button = tk.Button(row, font=font if term else bold, bg=surface, fg=ink if term else accent,
                               borderwidth=0, relief="flat", highlightthickness=0, cursor="hand2",
                               activebackground=surface, activeforeground=accent, padx=0, pady=1,
                               anchor="w", justify="left", text=labels[term or domain][language])
            button.pack(side="left", fill="x", expand=True)
            if term:
                button.configure(command=control.invoke)
                button.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(50, e.width - 4)))
            else:
                icon = section_icon(domain, round(16 * scale))
                button.icon = icon
                button.configure(image=icon, compound="left", padx=5, command=lambda d=domain: toggle(d))
                panels[domain] = panel, button
                tk.Frame(section, height=1, bg="#EDE6DC").pack(fill="x", padx=pad)
                toggle(domain)
        if len(groups) > 2 and not any(k.partition("/")[0] == domain for k in chosen):
            toggle(domain)

    def save():
        keys = ("all",) if everything.get() else tuple(
            k for key in flags for k in (key, "!" + key) if k in chosen)
        if keys and on_save(keys):
            dialog.destroy()
        else:
            note.configure(text=strings["preference_error"])
            note.pack(anchor="w")

    accept = ttk.Button(actions, text=strings["save_categories"], style="Accent.TButton", command=save)
    accept.pack(side="right")
    ttk.Button(actions, text=strings["cancel"], style="Quiet.TButton", command=dialog.destroy).pack(side="right", padx=6)
    layout()
    body.bind("<Configure>", layout, add="+")
    paint()
    dialog.update_idletasks()
    body.master.configure(height=min(limit, body.winfo_reqheight()))
    return dialog


def image_list(parent, strings, records, cache, restore, *, weight=None, change_weight=None):
    group = "favorites" if weight is not None else "excluded"
    dialog = tk.Toplevel(parent)
    dialog.transient(parent)
    dialog.title(strings[group])
    sheet = ttk.Frame(dialog, padding=16)
    sheet.pack(fill="both", expand=True)
    count = ttk.Label(sheet, style="Section.TLabel")
    count.pack(anchor="w", pady=(0, 8))
    ttk.Button(sheet, text=strings["close"], command=dialog.destroy).pack(side="bottom", anchor="e", pady=(8, 0))
    if weight is not None:
        frequency = ttk.Frame(sheet)
        frequency.pack(fill="x", pady=(0, 12))
        ttk.Label(frequency, text=strings["favorite_weight"]).pack(side="left")
        picker = ttk.Combobox(frequency, values=("1×", "2×", "3×", "5×"), width=4, state="readonly")
        picker.set(f"{weight}×")
        picker.pack(side="right", padx=(12, 0))
        picker.bind("<<ComboboxSelected>>", lambda _: change_weight(int(picker.get()[:-1])))
    face = ttk.Style(dialog).lookup(".", "font") or "TkDefaultFont"
    scale = max(1, tkfont.Font(root=dialog, font=face).metrics("linespace") / 17)
    width = min(round(520 * scale), int(dialog.winfo_screenwidth() * .8))
    limit = min(round(380 * scale), int(dialog.winfo_screenheight() * .55))
    body = scroll_area(dialog, sheet, width, limit)

    def update():
        total = len(body.winfo_children())
        count.configure(text=strings["no_favorites"] if not total and weight is not None
                        else f"{strings[group]}  ·  {total}")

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
        ttk.Button(row, text=strings["restore" if weight is None else "remove"], command=lambda r=row, i=item: recover(r, i)).pack(side="right")
        title = record["title"] + "\n" + (record["creator"] or record["source"])
        label = ttk.Label(row, text=title, wraplength=max(110, width - 90 - round(130 * scale)))
        label.pack(side="left", fill="x", expand=True)
        label.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(70, e.width - 6)))
    update()
    dialog.update_idletasks()
    body.master.configure(height=min(limit, max(4, body.winfo_reqheight())))
    return dialog

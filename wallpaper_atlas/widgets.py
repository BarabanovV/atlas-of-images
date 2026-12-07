from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk


def switch_style(parent, scale):
    style = ttk.Style(parent)
    style.configure("Switch.TCheckbutton", padding=(4, 2))
    style.layout("Switch.TCheckbutton", [
        ("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("Checkbutton.focus", {"sticky": "nswe", "children": [
                ("Checkbutton.label", {"sticky": "nswe"}),
            ]}),
        ]}),
    ])
    off = style.lookup(".", "bordercolor") or "#CDB99D"
    on = style.lookup("Accent.TButton", "background") or "#622D3B"
    knob = style.lookup("Accent.TButton", "foreground") or "#FFFCF6"
    images = []
    for left, color in ((12, off), (76, on)):
        track = Image.new("RGBA", (144, 80))
        draw = ImageDraw.Draw(track)
        draw.rounded_rectangle((0, 0, 143, 79), radius=40, fill=color)
        draw.ellipse((left, 12, left + 55, 67), fill=knob)
        image = track.resize((round(36 * scale), round(20 * scale)), Image.Resampling.LANCZOS)
        images.append(ImageTk.PhotoImage(image, master=parent))
    return tuple(images)


def switch(parent, images, *, compound="right", **options):
    off, on = images
    return ttk.Checkbutton(parent, takefocus=True, style="Switch.TCheckbutton",
                           compound=compound, image=(off, "selected", on), **options)

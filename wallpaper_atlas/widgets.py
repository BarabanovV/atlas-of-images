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

    def rgb(widget, option, fallback):
        color = style.lookup(widget, option) or fallback
        return tuple(channel // 257 for channel in parent.winfo_rgb(color))

    off = rgb(".", "bordercolor", "#CDB99D")
    on = rgb("Accent.TButton", "background", "#622D3B")
    knob = rgb("Accent.TButton", "foreground", "#FFFCF6")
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

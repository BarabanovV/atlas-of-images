from importlib.resources import files

from PIL import Image


def icon_image(size=64):
    with files("wallpaper_atlas").joinpath("assets", "atlas-icon.png").open("rb") as resource:
        with Image.open(resource) as image:
            return image.resize((size, size), Image.Resampling.LANCZOS)

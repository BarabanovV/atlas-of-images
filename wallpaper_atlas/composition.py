from PIL import Image, ImageOps


def compose_wallpaper(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Fit the entire image over a smooth field sampled from its colors."""
    original = image if image.mode == "RGB" else image.convert("RGB")
    fitted = ImageOps.contain(original, size, Image.Resampling.LANCZOS)
    if fitted.size == size:
        return fitted
    swatches = original.resize((3, 3), Image.Resampling.BOX)
    background = swatches.resize(size, Image.Resampling.BICUBIC)
    offset = ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2)
    background.paste(fitted, offset)
    return background

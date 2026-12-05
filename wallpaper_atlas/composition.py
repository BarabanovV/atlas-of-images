from PIL import Image, ImageOps


def frame_painting(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Fit the entire painting over a smooth field sampled from its colors."""
    painting = image.convert("RGB")
    fitted = ImageOps.contain(painting, size, Image.Resampling.LANCZOS)
    if fitted.size == size:
        return fitted
    swatches = painting.resize((3, 3), Image.Resampling.BOX)
    background = swatches.resize(size, Image.Resampling.BICUBIC)
    offset = ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2)
    background.paste(fitted, offset)
    return background

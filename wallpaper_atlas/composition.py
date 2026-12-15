from math import exp
from random import Random

from PIL import Image, ImageEnhance, ImageMath, ImageOps

BACKGROUND_STYLES = ("glow", "gallery", "blur")
DEFAULT_STYLE = "glow"


def _curve(size, function):
    w, h = size
    row = Image.new("F", (w, 1))
    row.putdata([function((x + 0.5) / w) for x in range(w)])
    return row.resize(size, Image.Resampling.NEAREST)


def _soften(channel, radius):
    w, h = channel.size
    reduced = tuple(max(1, round(d / max(1.0, 2.45 * radius))) for d in (w, h))
    return channel.convert("F").resize(reduced, Image.Resampling.BILINEAR).resize(
        (w, h), Image.Resampling.BICUBIC)


def _color_field(edge, width, style):
    height = edge.height
    size = width, height
    if style == "gallery":
        shadow = _curve(size, lambda t: 12 * exp(-t * width / (0.014 * height)) + 4 * t ** 2)
        for base in (40, 36, 34):
            yield shadow.point(lambda value: value * -1 + base)
        return
    if style == "glow":
        strip = edge.crop((0, 0, max(1, round(edge.width * 0.13)), height))
        line = strip.resize((1, height), Image.Resampling.BOX)
        field = ImageEnhance.Color(line).enhance(1.48)
        radii = min(height * 0.046, width * 0.38), height * 0.14
        span = min(1.0, width / (0.32 * height))
        falloff = _curve(size, lambda t: (0.91 - 0.07 * span) * (1 - t) ** (1.1 + 0.55 * span) + 0.055)
        mix = _curve(size, lambda t: t)
        base = (17, 16, 19)
    elif style == "blur":
        depth = max(1, min(round(edge.width * 0.72), round(width * 0.82)))
        field = edge.crop((0, 0, depth, height)).resize(size, Image.Resampling.BILINEAR)
        radii = min(0.033 * height, width * 0.16), min(0.081 * height, width * 0.48)
        falloff = _curve(size, lambda t: 0.96 - 0.25 * t)
        mix = _curve(size, lambda t: 1 - (1 - t) ** 1.7)
        base = (24, 23, 22)
    else:
        raise ValueError(style)
    for channel, floor in zip(field.split(), base):
        near, far = (_soften(channel, r).resize(size) for r in radii)
        yield ImageMath.lambda_eval(
            lambda p: (p['a'] + (p['b'] - p['a']) * p['m'] - floor) * p['w'] + floor,
            a=near, b=far, m=mix, w=falloff,
        )


def _noise(size, seed):
    rng = Random(seed)
    pixels = Image.frombytes("L", size, rng.randbytes(size[0] * size[1]))
    return pixels.point(lambda x: (x - 127.5) / 128 + 0.5, "F")


def _expand(planes, size, leading, transpose, seed):
    error = _noise(size, seed)
    channels = []
    for field in planes:
        if leading:
            field = ImageOps.mirror(field)
        if transpose:
            field = field.transpose(Image.Transpose.TRANSPOSE)
        full = field.resize(size, Image.Resampling.BICUBIC)
        rounded = ImageMath.lambda_eval(lambda p: p['x'] + p['e'], x=full, e=error)
        channels.append(rounded.convert("L"))
        del full, rounded
    return Image.merge("RGB", channels)


def compose_wallpaper(image: Image.Image, size: tuple[int, int], style: str = DEFAULT_STYLE) -> Image.Image:
    if style not in BACKGROUND_STYLES:
        raise ValueError(style)
    original = image if image.mode == "RGB" else image.convert("RGB")
    if original.width * size[1] < original.height:
        fitted = original.resize((1, size[1]), Image.Resampling.LANCZOS)
    elif original.height * size[0] < original.width:
        fitted = original.resize((size[0], 1), Image.Resampling.LANCZOS)
    else:
        fitted = ImageOps.contain(original, size, Image.Resampling.LANCZOS)
    if fitted.size == size:
        return fitted
    left = (size[0] - fitted.width) // 2
    top = (size[1] - fitted.height) // 2
    horizontal = fitted.width == size[0]
    span, length = fitted.size[::-1] if horizontal else fitted.size
    extra = (size[1] if horizontal else size[0]) - span
    samples = 192
    sample_size = max(1, min(768, round(samples * span / length))), samples
    tile = fitted.resize(sample_size[::-1] if horizontal else sample_size, Image.Resampling.BOX)
    if horizontal:
        tile = tile.transpose(Image.Transpose.TRANSPOSE)
    screen = Image.new("RGB", size)
    for leading, space in [(True, extra // 2), (False, extra - extra // 2)]:
        if not space:
            continue
        edge = tile if leading else ImageOps.mirror(tile)
        width = max(2, min(768, round(samples * space / length)))
        fields = _color_field(edge, width, style)
        offset = 0 if leading else extra // 2 + span
        if horizontal:
            origin, target = (0, offset), (length, space)
        else:
            origin, target = (offset, 0), (space, length)
        screen.paste(_expand(fields, target, leading, horizontal, 411 + leading), origin)
    screen.paste(fitted, (left, top))
    return screen


def save_wallpaper(canvas, path):
    canvas.save(path, format="JPEG", quality=96, subsampling=0, keep_rgb=True)

"""Crop upright source pixels to a file. Boxes are (left, top, right, bottom), upper bounds excluded."""

from pathlib import Path

from PIL import Image, ImageOps


def checked_box(box, size):
    if box is None:
        return (0, 0, *size)
    left, top, right, bottom = box
    if not (0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]):
        raise ValueError(f"box {box} is empty or outside image {size}")
    return left, top, right, bottom


def crop_image(image, box, output):
    """Crop a path or an already-oriented Pillow image, preserving its native pixel mode."""
    if isinstance(image, (str, Path)):
        with Image.open(image) as source:
            image = ImageOps.exif_transpose(source)
    cropped = image.crop(checked_box(box, image.size))
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    cropped.save(output)


def crop_regions(reference, render, regions, output):
    """Save matched native PNG pairs as output/name/{reference,render}.png for named boxes."""
    with Image.open(reference) as source, Image.open(render) as result:
        images = [ImageOps.exif_transpose(im) for im in (source, result)]
    if images[0].size != images[1].size:
        raise ValueError("reference and render must use the same native pixel grid")
    for name, box in regions.items():
        if not name or name in (".", "..") or Path(name).name != name:
            raise ValueError(f"expected a region name, got {name!r}")
        checked_box(box, images[0].size)
    for name, box in regions.items():
        for tag, image in zip(("reference", "render"), images):
            crop_image(image, box, Path(output)/name/(tag+".png"))

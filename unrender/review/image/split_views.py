"""Split one image row into files at native x pixel boundaries, optionally resize to (width, height)."""
from pathlib import Path

from PIL import Image, ImageOps


def split_views(source, outputs, cuts=None, size=None):
    if not outputs:
        raise ValueError("need at least one output")
    if size is not None and min(size) <= 0:
        raise ValueError("size must be positive")
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original)
    if cuts is None:
        cuts = [round(i * image.width / len(outputs)) for i in range(1, len(outputs))]
    edges = [0, *cuts, image.width]
    if len(cuts) != len(outputs) - 1 or any(a >= b for a, b in zip(edges, edges[1:])):
        raise ValueError(f"{len(outputs)} outputs need {len(outputs) - 1} increasing x cuts inside the image")
    for output, left, right in zip(outputs, edges, edges[1:]):
        panel = image.crop((left, 0, right, image.height))
        if size is not None:
            panel = panel.resize(tuple(size), Image.Resampling.LANCZOS)
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        panel.save(output)

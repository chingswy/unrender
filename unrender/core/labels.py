"""Read integer label planes and binary silhouette masks in upright native pixels."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps


def mask_plane(image, *, ids=False):
    """Read a native label plane, or alpha/luma for a binary silhouette."""
    if isinstance(image, (str, Path)):
        with Image.open(image) as source:
            image = ImageOps.exif_transpose(source)
    if isinstance(image, Image.Image) and not ids:
        if "A" in image.getbands() or "transparency" in image.info:
            image = image.convert("RGBA").getchannel("A")
        elif image.mode in ("P", "RGB"):
            image = image.convert("L")
    a = np.asarray(image)
    if a.ndim == 3 and not ids:
        a = a[:, :, 3] if a.shape[2] == 4 else cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    if a.ndim != 2 or a.dtype.kind not in "uib":
        raise ValueError("expected a two-dimensional integer ID image or mask")
    if ids:
        return a
    if a.max() <= 1:
        return a != 0
    limit = 32767 if a.dtype == np.uint16 else 127
    return a > limit

"""Read scene-linear float RGB(A) EXRs in Rec.709 primaries and return linear RGB or 8-bit display sRGB."""

import os

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")

import cv2
import numpy as np

from .resolution import WORKING_SHORT_EDGE, working_size


def read_exr(path):
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if raw is None or raw.dtype != np.float32 or raw.ndim != 3 or raw.shape[2] not in (3, 4):
        raise ValueError(f"expected a floating-point RGB OpenEXR at {path}")
    return np.ascontiguousarray(raw[..., 2::-1])


def exr_display(path, *, ev=0, short_edge=WORKING_SHORT_EDGE):
    """Apply exposure in stops before the sRGB transfer and round to 8-bit display levels."""
    linear = read_exr(path)
    if short_edge is not None:
        size = working_size(linear.shape[1::-1], short_edge)
        interpolation = cv2.INTER_AREA if size[0] < linear.shape[1] else cv2.INTER_LINEAR
        linear = cv2.resize(linear, size, interpolation=interpolation)
    linear = np.maximum(linear * np.float32(2**ev), 0)
    if not np.isfinite(linear).all():
        raise ValueError(f"non-finite radiance in {path}")
    srgb = np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear**(1/2.4) - .055)
    return np.uint8(np.rint(255 * srgb.clip(0, 1)))

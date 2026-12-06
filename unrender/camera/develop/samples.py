"""Sample named half-open xyxy boxes on upright registered RGB arrays.

Boxes use integer native pixels, x right, y down. Each record has a name,
a box and an explicit 'fit' or 'holdout' split. Returns one RGB per box.
"""

from numbers import Integral

import numpy as np


def crop(image, box):
    h, w = image.shape[:2]
    x, y, right, bottom = box
    if not all(isinstance(v, Integral) for v in box) or not (0 <= x < right <= w and 0 <= y < bottom <= h):
        raise ValueError(f"Invalid native box {box} for {w}×{h}")
    return image[y:bottom, x:right]


def sample_boxes(image, regions, statistic):
    reduce = {"mean": np.mean, "median": np.median}[statistic]
    return np.stack([reduce(crop(image, r["box"]), axis=(0, 1)) for r in regions])


def train_mask(regions):
    splits = [r["split"] for r in regions]
    if set(splits) != {"fit", "holdout"}:
        raise ValueError("Supply explicit fit and holdout samples")
    return np.array([s == "fit" for s in splits])


def reference_float(image):
    if image.dtype == np.uint8:
        return image.astype(np.float64) / 255
    if not np.issubdtype(image.dtype, np.floating) or not (
        np.isfinite(image).all() and image.min() >= 0 and image.max() <= 1
    ):
        raise ValueError("Expected sRGB uint8 codes or floating sRGB in [0, 1]")
    return image

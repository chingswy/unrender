"""Compare binary silhouettes or integer IDs on the reference grid. Signed landmarks are render minus reference pixels."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from unrender.core.labels import mask_plane
from unrender.core.reference import align_rgb, as_rgb
from unrender.core.resolution import WORKING_SHORT_EDGE, check_alignment, working_size


def align_labels(a, shape, *, reference_size=None, name="mask", notes=None):
    """Nearest-neighbour alignment, preserving the source ID dtype and palette indices."""
    target = shape[::-1]
    check_alignment(a.shape[::-1], reference_size or target, target, "nearest", name, notes)
    if a.shape == shape:
        return a
    y = np.arange(shape[0], dtype=np.int64) * a.shape[0] // shape[0]
    x = np.arange(shape[1], dtype=np.int64) * a.shape[1] // shape[1]
    return a[np.ix_(y, x)]


def mask_on_grid(mask, shape, short_edge):
    """Align integer samples to the already-selected reference grid."""
    return align_labels(mask, shape)


def landmarks(mask):
    rows = np.flatnonzero(mask.any(axis=1))
    if not rows.size:
        return None
    left = mask.argmax(axis=1)
    right = mask.shape[1] - 1 - mask[:, ::-1].argmax(axis=1)
    widths = right[rows] - left[rows] + 1
    widest = rows[widths == widths.max()]
    y = widest[len(widest)//2]
    return dict(top=int(rows[0]), bottom=int(rows[-1]), max_row_width=int(widths.max()),
                widest_row=int(y), widest_left=int(left[y]), widest_right=int(right[y]))


def _measure(a, b):
    r, m = landmarks(a), landmarks(b)
    intersection = int(np.count_nonzero(a & b))
    union = int(np.count_nonzero(a | b))
    return dict(iou=intersection / union if union else None, intersection=intersection, union=union,
                empty_reference=r is None, empty_render=m is None, reference=r, render=m,
                residual_px={k: m[k]-r[k] for k in r} if r and m else None)


def _aligned_masks(reference, render, ids, short_edge, notes):
    a, b = (mask_plane(im, ids=ids) for im in (reference, render))
    shape = a.shape if short_edge is None else working_size(a.shape[::-1], short_edge)[::-1]
    reference_size = a.shape[::-1]
    return (align_labels(a, shape, reference_size=reference_size, name="reference mask", notes=notes),
            align_labels(b, shape, reference_size=reference_size, name="render mask", notes=notes),
            reference_size)


def measure(ref_mask, render_mask, *, label=None, short_edge=WORKING_SHORT_EDGE, notes=None):
    a, b, _ = _aligned_masks(ref_mask, render_mask, label is not None, short_edge, notes)
    if label is not None:
        a, b = a == label, b == label
    return _measure(a, b)


def per_id(ref_mask, render_mask, labels=None, *, short_edge=WORKING_SHORT_EDGE, notes=None):
    """Score specified IDs, or the union of all IDs (including background)."""
    a, b, _ = _aligned_masks(ref_mask, render_mask, True, short_edge, notes)
    if labels is None:
        labels = np.union1d(np.unique(a), np.unique(b))
    return {str(i): _measure(a == i, b == i) for i in labels}


def contour_overlay(ref_mask, render_mask, *, label=None, background=None, short_edge=WORKING_SHORT_EDGE, notes=None):
    """Return RGB contours, cyan render and red reference, with yellow overlap."""
    a, b, reference_size = _aligned_masks(ref_mask, render_mask, label is not None, short_edge, notes)
    if label is not None:
        a, b = a == label, b == label
    if background is None:
        image = np.zeros((*a.shape, 3), np.uint8)
    else:
        bg = as_rgb(background)
        image = np.array(align_rgb(bg, reference_size, a.shape[::-1], "overlay background", notes))
    def outline(m):
        eroded = cv2.erode(m.astype("uint8"), np.ones((3, 3), np.uint8), borderValue=0)
        return m & (eroded == 0)
    x, y = outline(a), outline(b)
    image[x], image[y], image[x & y] = (255, 0, 0), (0, 255, 255), (255, 255, 0)
    return Image.fromarray(image)

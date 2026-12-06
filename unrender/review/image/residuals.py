"""Rank visible residuals per working-grid label ID and find the strongest fixed-size pixel window in each group."""

import cv2
import numpy as np

from unrender.core.reference import as_rgb, registered
from unrender.core.resolution import WORKING_SHORT_EDGE
from .silhouette import align_labels
from unrender.core.labels import mask_plane


def rank_residuals(reference, render, labels, *, window_px, names=None, sigma_px=3., threshold=12., short_edge=WORKING_SHORT_EDGE, notes=None):
    """Sum above-threshold smoothed RGB RMS in 8-bit levels. Report raw unit-range MAE/MSE on each ID."""
    reference = as_rgb(reference)
    a, b = registered(reference, render, short_edge=short_edge, notes=notes)
    ids = align_labels(mask_plane(labels, ids=True), a.shape[:2], reference_size=reference.size, name="labels", notes=notes)
    h, w = a.shape[:2]
    ww, wh = window_px
    if not (0 < ww <= w and 0 < wh <= h):
        raise ValueError("labels must match the image and the positive window must fit")
    if sigma_px < 0 or threshold < 0:
        raise ValueError("sigma and threshold must be nonnegative")
    diff = a.astype(np.float32) - b
    smooth = cv2.GaussianBlur(diff, (0, 0), sigma_px) if sigma_px else diff
    contrast = np.sqrt(np.square(smooth).mean(axis=2))
    if names is None:
        names = {i: str(i) for i in np.unique(ids)}
    elif isinstance(names, list):
        names = dict(enumerate(names))
    ranking = []
    for key, title in names.items():
        group = ids == int(key)
        ys, xs = np.nonzero(group & (contrast >= threshold))
        if not len(xs):
            continue
        values = contrast[ys, xs]
        weights = np.zeros_like(contrast)
        weights[ys, xs] = values
        integral = cv2.integral(weights)
        scores = integral[wh:, ww:] + integral[:-wh, :-ww] - integral[wh:, :-ww] - integral[:-wh, ww:]
        y, x = map(int, np.unravel_index(scores.argmax(), scores.shape))
        raw = diff[group]
        ranking.append(dict(id=int(key), feature=title, pixels=len(raw), visible_pixels=len(xs),
                            mae=float(np.abs(raw).mean(dtype="d")/255),
                            mse=float(np.square(raw).mean(dtype="d")/65025),
                            mean_contrast=float(values.mean(dtype="d")), area_times_contrast=float(values.sum(dtype="d")),
                            native_extent=[int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)],
                            detail_box=[x, y, x+ww, y+wh]))
    return sorted(ranking, key=lambda row: -row["area_times_contrast"])

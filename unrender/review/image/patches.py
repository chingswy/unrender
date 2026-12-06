"""Measure named working-grid boxes/masks in registered upright sRGB pairs. RGB/luma use 8-bit levels, errors use 0..1."""

import cv2
import numpy as np

from .crop import checked_box
from unrender.core.reference import as_rgb, registered
from unrender.core.resolution import WORKING_SHORT_EDGE
from .silhouette import align_labels
from unrender.core.labels import mask_plane


def _values(rgb):
    mean = rgb.mean(axis=0)
    lab = cv2.cvtColor(np.float32([[mean]]) / 255, cv2.COLOR_RGB2LAB)[0, 0]
    luma = cv2.cvtColor(rgb.reshape(-1, 1, 3), cv2.COLOR_RGB2GRAY)
    return dict(mean_rgb=mean.tolist(), median_rgb=np.median(rgb, axis=0).tolist(),
                lab_of_mean=lab.tolist(), luma_p10=float(np.percentile(luma, 10)),
                luma_p90=float(np.percentile(luma, 90)))


def patch_stats(reference, render, regions, *, short_edge=WORKING_SHORT_EDGE, notes=None):
    """Map each name to a box or {box, mask}. Mask is a working-grid binary/alpha plane."""
    reference = as_rgb(reference)
    ref, ren = registered(reference, render, short_edge=short_edge, notes=notes)
    h, w = ref.shape[:2]
    results = {}
    for name, region in regions.items():
        spec = region if isinstance(region, dict) else {"box": region}
        x, y, r, b = checked_box(spec.get("box"), (w, h))
        a, c = ref[y:b, x:r], ren[y:b, x:r]
        if "mask" in spec:
            mask = align_labels(mask_plane(spec["mask"]), (h, w), reference_size=reference.size,
                                name=f"{name} mask", notes=notes)
            a, c = a[mask[y:b, x:r]], c[mask[y:b, x:r]]
        a, c = a.reshape(-1, 3), c.reshape(-1, 3)
        if not len(a):
            results[name] = dict(count=0, reference=None, render=None, deltaE76=None, mae=None, mse=None)
            continue
        u, v = _values(a), _values(c)
        diff = (a.astype(np.float32) - c) / 255
        results[name] = dict(count=len(a), reference=u, render=v,
                             deltaE76=float(np.linalg.norm(np.subtract(u["lab_of_mean"], v["lab_of_mean"]))),
                             mae=float(np.abs(diff).mean(dtype="d")), mse=float(np.square(diff).mean(dtype="d")))
    return results

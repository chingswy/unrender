"""Sample registered RGB images along directed working-pixel normals. Report signed offset and separate optical 10–90% widths."""

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from unrender.core.reference import registered
from unrender.core.resolution import WORKING_SHORT_EDGE


def _location(profile, offsets, mode):
    smooth = gaussian_filter1d(profile, 3)
    if np.ptp(smooth) < 1e-5:
        return None
    if mode == "ridge":
        weights = np.maximum(smooth - (smooth.min() + .48*np.ptp(smooth)), 0)
        return float(np.average(offsets, weights=weights))
    gradient = np.gradient(smooth, offsets)
    score = gradient if mode == "rise" else -gradient
    i = score.argmax()
    return float(offsets[i]) if score[i] > 0 and 0 < i < len(offsets)-1 else None


def _width(profile, offsets, mode):
    # A ridge has two transitions. Measure either flank with its own rise/fall trace.
    if mode == "ridge":
        return None
    smooth = gaussian_filter1d(profile, 2.2)
    ends = min(13, max(1, len(smooth)//8))
    base = smooth[:ends].mean()
    span = smooth[-ends:].mean() - base
    if span * (1 if mode == "rise" else -1) < 1:
        return None
    z = (smooth-base)/span
    if np.abs(np.diff(z)).sum() > 2.1:
        return None
    monotonic = np.maximum.accumulate(z)
    if monotonic[0] > .1 or monotonic[-1] < .9:
        return None
    lo, hi = np.interp([.1, .9], monotonic, offsets)
    return float(hi-lo)


def edge_profiles(reference, render, traces, *, offsets_px, short_edge=WORKING_SHORT_EDGE, notes=None):
    """Traces have name, xy (pixel centre), normal (direction), mode (rise, fall, ridge).
    Repeated names share an offset summary. Widths are independently measured on each RGB channel.
    """
    a, b = registered(reference, render, short_edge=short_edge, notes=notes)
    t = np.asarray(offsets_px, dtype=float)
    if t.ndim != 1 or len(t) < 5 or t[1] <= t[0] or not np.allclose(np.diff(t), t[1]-t[0]):
        raise ValueError("supply at least five increasing, uniformly spaced offsets in pixels")
    gray = [cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype("f") for im in (a, b)]
    rows, groups = [], {}
    for trace in traces:
        name, mode = trace["name"], trace.get("mode", "rise")
        xy, n = np.asarray(trace["xy"], float), np.asarray(trace["normal"], float)
        if mode not in ("rise", "fall", "ridge") or n.shape != (2,) or xy.shape != (2,) or not np.linalg.norm(n):
            raise ValueError(f"{name}: expected xy, nonzero normal and rise/fall/ridge mode")
        p = xy + t[:, None]*n/np.linalg.norm(n)
        u, v = p.T.astype(np.float32)
        row = dict(name=name, xy=xy.tolist(), mode=mode, reference=None, render=None, offset_px=None)
        errors = groups.setdefault(name, [])
        if u.min() < 0 or v.min() < 0 or u.max() > a.shape[1]-1 or v.max() > a.shape[0]-1:
            row["status"] = "outside"
        else:
            for key, image, luminance in zip(("reference", "render"), (a, b), gray):
                scan = cv2.remap(image, u[:, None], v[:, None], cv2.INTER_LINEAR)
                luma = cv2.remap(luminance, u[:, None], v[:, None], cv2.INTER_LINEAR).ravel().astype(float)
                row[key] = dict(location_px=_location(luma, t, mode),
                                width_10_90_rgb_px=[_width(ch.astype("f"), t, mode) for ch in scan[:, 0].T])
            left, right = (row[key]["location_px"] for key in ("reference", "render"))
            row["status"] = "unresolved" if left is None or right is None else "ok"
            if row["status"] == "ok":
                row["offset_px"] = right-left
                errors.append(abs(right-left))
        rows.append(row)
    summary = {name: dict(count=len(errors), median_abs_px=float(np.median(errors)) if errors else None,
                          p95_abs_px=float(np.percentile(errors, 95)) if errors else None) for name, errors in groups.items()}
    return dict(scans=rows, summary=summary)

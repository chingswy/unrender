"""Fit sensor settings by developing seeded trials and measuring decoded RGB.

Directed edge endpoints and half-open flat boxes use native pixels (x right,
y down). Edge widths are 10–90% normal distances in pixels; overshoot and
flat-patch luma/chroma deviations are in 8-bit sRGB display codes.
"""

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from . import channel, develop
from .io import WORKING_SHORT_EDGE, load_json, load_profile, read_depth, read_registered, write_json
from .samples import crop, train_mask

REC709 = np.array([0.2126, 0.7152, 0.0722])


def flat_stats(chip):
    if min(chip.shape[:2]) <= 10:
        raise ValueError("A flat box must span at least 11 pixels on each axis")
    a = np.float32(chip)
    y = np.float32(a @ REC709)
    soft = cv2.GaussianBlur(y, (0, 0), 1.2)
    high = y - soft
    band = soft - cv2.GaussianBlur(y, (0, 0), 4)
    rb = a[..., 0] - a[..., 2]
    rb -= cv2.GaussianBlur(rb, (0, 0), 1.2)
    return {
        "luma_mean": float(y.mean()),
        "luma_highpass": float(high[4:-4, 4:-4].std()),
        "luma_band_1_to_4": float(band[5:-5, 5:-5].std()),
        "red_blue_highpass": float(rb[4:-4, 4:-4].std()),
    }


def strips(im, stations, centres, offsets, axis):
    a = np.broadcast_to(stations[:, None], (len(stations), len(offsets))).astype("float32")
    b = np.float32(centres[:, None] + offsets)
    x, y = (b, a) if axis == "x" else (a, b)
    return cv2.remap(im, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def crossing(norm, offset, fraction):
    ids = np.flatnonzero((norm[:-1] < fraction) & (norm[1:] >= fraction))
    if not len(ids):
        return np.nan
    k = ids[np.argmin(abs(offset[ids]))]
    return offset[k] + (fraction - norm[k]) * (offset[k + 1] - offset[k]) / (norm[k + 1] - norm[k])


def edge(im, description):
    axis, sign, search = (description[k] for k in ("axis", "sign", "search_px"))
    if axis not in ("x", "y") or sign not in (-1, 1) or search < 2:
        raise ValueError("An edge needs scan axis x/y, sign ±1 and search radius >= 2 px")
    i = 1 if axis == "x" else 0
    endpoints = np.array(description["segment"], dtype=float).reshape(2, 2)
    if np.any(endpoints < 0) or np.any(endpoints >= im.shape[1::-1]):
        raise ValueError("Edge endpoints must lie inside the image")
    a, b = endpoints[np.argsort(endpoints[:, i])]
    stations = np.arange(round(a[i]), round(b[i]), 2)
    if len(stations) < 3:
        raise ValueError("An edge needs three scan stations along its tangent")
    expected = np.interp(stations, [a[i], b[i]], [a[1 - i], b[1 - i]])
    offsets = np.arange(-search, search + 0.01, 0.5)
    strip = strips(im, stations, expected, offsets, axis).astype("float32") @ REC709
    deriv = sign * np.gradient(gaussian_filter1d(strip, 2, axis=1), axis=1)
    detected = expected + offsets[np.argmax(deriv[:, 3:-3], axis=1) + 3]
    fit = np.polyfit(stations, detected, 1)
    for _ in range(4):
        residual = detected - np.polyval(fit, stations)
        deviations = np.abs(residual - np.median(residual))
        keep = deviations < max(1.2, 2.5 * np.median(deviations))
        fit = np.polyfit(stations[keep], detected[keep], 1)
    centres = np.polyval(fit, stations)
    if description.get("curved"):
        centres = gaussian_filter1d(np.clip(detected, centres - 6, centres + 6), 5)
    offsets = np.arange(-15, 15.01, 0.125)
    scans = strips(im, stations, centres, offsets * np.hypot(1, fit[0]), axis).astype("float32")
    profile = np.median(scans[keep], axis=0)
    widths, overshoots = [], []
    core = (offsets >= -6) & (offsets <= 6)
    for p in profile.T:
        vals = sign * p
        lo = np.median(vals[(offsets >= -7) & (offsets <= -4)])
        if description.get("trough"):
            lo = np.percentile(vals[(offsets >= -5) & (offsets <= -0.75)], 10)
        hi = np.median(vals[(offsets >= 4) & (offsets <= 7)])
        norm = (vals[core] - lo) / max(hi - lo, 0.01)
        width = crossing(norm, offsets[core], 0.9) - crossing(norm, offsets[core], 0.1)
        widths.append(round(float(width), 3) if hi - lo >= 5 and np.isfinite(width) and width > 0 else None)
        overshoots.append(
            round(float(max(0, np.percentile(vals[(offsets >= 2) & (offsets <= 10)], 95) - hi)), 3)
        )
    return {
        "width_RGB": widths,
        "bright_side_overshoot_RGB": overshoots,
        "line_fit_rms_px": float(np.sqrt(np.mean((detected[keep] - centres[keep]) ** 2))),
        "support_fraction": float(keep.mean()),
    }


def fit_sensor(linear, reference_srgb, profile, edges, flats, *, seed, candidates, depth=None):
    if reference_srgb.dtype != np.uint8 or reference_srgb.shape != linear.shape:
        raise ValueError("Expected registered uint8 reference RGB at the linear image size")
    if profile["model"] == "channel_curve":
        profile = channel.settings(profile)
    samples = [*edges, *flats]
    train = train_mask(samples)
    if len({r["name"] for r in samples}) != len(samples):
        raise ValueError("Sensor sample names must be unique")
    if not candidates:
        raise ValueError("Supply candidate sensor settings")

    def measure(im):
        stats = {r["name"]: edge(im, r) for r in edges}
        for r in flats:
            stats[r["name"]] = flat_stats(crop(im, r["box"]))
        return stats

    observed = measure(reference_srgb)

    def errors(stats):
        terms = []
        for e in edges:
            name = e["name"]
            actual = np.asarray(stats[name]["width_RGB"], dtype=float)
            goal = np.asarray(observed[name]["width_RGB"], dtype=float)
            valid = np.isfinite(goal)
            if not valid.any():
                raise ValueError(f"No measurable reference transition for {name!r}")
            # Keep each observed channel in the score even if a trial loses its edge.
            ratios = np.log(np.maximum(0.3, actual[valid]) / goal[valid])
            width = np.mean(np.where(np.isfinite(ratios), np.abs(ratios), 3.0))
            overshoot = np.subtract(
                stats[name]["bright_side_overshoot_RGB"], observed[name]["bright_side_overshoot_RGB"]
            )
            terms.append(width + 0.18 * np.minimum(abs(overshoot) / 16, 1).mean())
        for f in flats:
            name = f["name"]
            keys = ("luma_highpass", "luma_band_1_to_4", "red_blue_highpass")
            delta = [stats[name][k] - observed[name][k] for k in keys]
            terms.append(np.mean(np.abs(delta) / np.array([0.85, 0.7, 0.6])))
        return np.array(terms)

    trials = []
    for settings in [{}, *(s for s in candidates if s)]:
        if unknown := (settings.keys() - profile.keys()):
            raise ValueError(f"Unknown profile settings {sorted(unknown)}")
        im = develop(linear, {**profile, **settings}, seed=seed, depth=depth)
        measured = measure(im)
        values = errors(measured)
        trials.append(
            {
                "settings": settings,
                "fit": float(values[train].mean()),
                "holdout": float(values[~train].mean()),
                "measurements": measured,
            }
        )
    best = min(trials, key=lambda t: t["fit"])
    return best["settings"], {"seed": seed, "samples": samples, "reference": observed, "trials": trials}


def fit_sensor_files(raw, reference, profile, samples, seed, out, depth=None, short_edge=WORKING_SHORT_EDGE):
    linear, target, original = read_registered(raw, reference, short_edge)
    spec = load_json(samples)
    z = None if depth is None else read_depth(depth, original, linear.shape[1::-1])
    selected, metrics = fit_sensor(
        linear,
        target,
        load_profile(profile),
        spec["edges"],
        spec["flats"],
        seed=seed,
        candidates=spec["candidates"],
        depth=z,
    )
    write_json(out, {"settings": selected, "size": linear.shape[1::-1], "metrics": metrics})

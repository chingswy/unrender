"""Fit exposure (EV), linear RGB balance and a monotone response on registered chips.

Top-left half-open xyxy boxes are sampled by median. Reference values are
8-bit sRGB or floats in [0,1]. Fit and spatial holdout errors are reported
in 8-bit codes. Green balance, curve endpoints and a middle knot fix the
exposure gauge; a profile with locked exposure can release the middle knot.
"""

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares

from . import channel, luminance, scatter
from .io import (
    LUMA,
    WORKING_SHORT_EDGE,
    load_json,
    load_profile,
    read_depth,
    read_registered,
    srgb,
    write_json,
    write_profile,
)
from .samples import reference_float, sample_boxes, train_mask


def fit_response(linear, reference_srgb, chips, initial_profile, *, depth=None):
    cfg = initial_profile
    model = cfg["model"]
    if model == "channel_curve":
        cfg = channel.settings(cfg)
    options = cfg.get("response_fit", {})
    train = train_mask(chips)
    if linear.shape != reference_srgb.shape:
        raise ValueError("Linear render and reference must be registered on the same grid")

    def sample(image):
        return sample_boxes(image, chips, "median").astype(float)

    goal = reference_float(sample(reference_srgb) / (255 if reference_srgb.dtype == np.uint8 else 1))
    fit_ev = options.get("fit_exposure", True)
    params = {
        "exposure_ev": cfg.get("exposure_ev", 0),
        "red": cfg["white_balance"][0],
        "blue": cfg["white_balance"][2],
    }
    limits = {"exposure_ev": [-2, 2], "red": [0.5, 2], "blue": [0.5, 2]}
    active = ["red", "blue"]
    if fit_ev:
        active.insert(0, "exposure_ev")
    curve = None
    if model in ("channel_curve", "luminance_curve"):
        channelwise = model == "channel_curve"
        x_key, y_key = ("input_codes", "output_codes") if channelwise else ("curve_in", "curve_out")
        knots, curve = np.asarray(cfg[x_key], float), np.asarray(cfg[y_key], float)
        if (
            knots.shape != curve.shape
            or len(knots) < 3
            or np.any(np.diff(knots) <= 0)
            or np.any(np.diff(curve) <= 0)
        ):
            raise ValueError("Expected strictly increasing input and output knots")
        free = list(options.get("free_knots", range(1, len(knots) - 1)))
        anchor = options.get(
            "anchor_index", int(np.argmin(abs(knots - (0.46 * (255 if channelwise else 1)))))
        )
        if fit_ev and not 0 < anchor < len(curve) - 1:
            raise ValueError("Exposure fitting needs an interior tone anchor")
        step = options.get("max_knot_shift", 0.045 * (255 if channelwise else 1))
        moving = []
        for i in free:
            if not 0 < i < len(curve) - 1:
                raise ValueError("Free knots must lie inside the fixed endpoints")
            if fit_ev and i == anchor:
                continue
            key = f"knot_{i}"
            moving.append((i, key))
            params[key] = curve[i]
            # Disjoint admissible intervals guarantee monotonicity during the solve.
            limits[key] = [
                max(curve[i] - step, (curve[i - 1] + curve[i]) / 2),
                min(curve[i] + step, (curve[i] + curve[i + 1]) / 2),
            ]
            active.append(key)
        params["saturation"] = cfg["saturation"]
        limits["saturation"] = [0.5, 1.6]
        active.append("saturation")
        if channelwise:
            raw = sample(channel.optics(linear, cfg))
        else:
            # Fit from unvignetted chips, then apply the trial vignette in the predictor.
            raw = sample(luminance.optics(linear, {**cfg, "vignette": 0}))
            radius = sample(luminance.radius2(*linear.shape[:2]))
            field = sample(luminance.surround(srgb(linear) @ LUMA, cfg))
            params.update(local_contrast=cfg["local_contrast"], vignette=cfg["vignette"])
            limits.update(local_contrast=[-0.30, 0.40], vignette=[0, 0.5])
    elif model == "dual_exposure":
        optical, radius = scatter.lens(np.maximum(linear, 0), cfg, depth)
        s = linear.shape[1] / cfg["reference_width"]
        local = scatter.gaussian(
            np.log2(np.maximum(optical @ LUMA, 1e-4)).clip(*cfg["local_log_range"]),
            cfg["local_radius_px"] * s,
        )
        raw, radius, field = sample(optical), sample(radius), sample(local)
        params["shoulder"] = cfg["shoulder"]
        limits["shoulder"] = [0.1, min(0.999, cfg["highlight_white"] - 0.001)]
        active.append("shoulder")
    else:
        raise ValueError(f"Unknown response model {model!r}")
    for key, (lo, hi) in options.get("bounds", {}).items():
        if key not in limits:
            raise ValueError(f"Unknown response parameter {key!r}")
        if key.startswith("knot_"):
            lo, hi = max(lo, limits[key][0]), min(hi, limits[key][1])
        limits[key] = [lo, hi]

    def coefficients(p):
        result = {
            "exposure_ev": p["exposure_ev"],
            "white_balance": [p["red"], cfg["white_balance"][1], p["blue"]],
        }
        if curve is not None:
            values = curve.copy()
            for i, key in moving:
                values[i] = p[key]
            result.update({y_key: values.tolist(), "saturation": p["saturation"]})
            if model == "luminance_curve":
                result.update(vignette=p["vignette"], local_contrast=p["local_contrast"])
        else:
            result["shoulder"] = p["shoulder"]
        return result

    def predict(p):
        c = coefficients(p)
        if model == "dual_exposure":
            return srgb(scatter.tone(raw, radius, field, {**cfg, **c}))
        z = raw * np.array(c["white_balance"]) * 2 ** c["exposure_ev"]
        if model == "channel_curve":
            codes = np.clip(255 * srgb(z), knots[0], knots[-1])
            rgb = PchipInterpolator(knots, c[y_key])(codes) / 255
            y = rgb @ LUMA
            return np.clip(y[:, None] + c["saturation"] * (rgb - y[:, None]), 0, 1)
        rgb = srgb(z * (1 - c["vignette"] * radius[:, None]))
        y = rgb @ LUMA
        adjusted = np.interp(y, knots, c[y_key])
        adjusted += c["local_contrast"] * np.clip(4 * y * (1 - y), 0, 1) * (y - field)
        return np.clip(adjusted[:, None] + c["saturation"] * (rgb - y[:, None]), 0, 1)

    # Family balancing uses the declared sample design; all residuals in the solve use fit rows.
    families = [c.get("family", c["name"]) for c in chips]
    weight = np.sqrt([4 / families.count(f) for f in families])

    def solve(keys):
        def unpack(x):
            return {**params, **dict(zip(keys, x))}

        def error(x):
            p = unpack(x)
            data = ((predict(p) - goal) * weight[:, None])[train].ravel()
            priors = [
                (p[k] - params[k]) * v
                for k, v in [
                    ("red", 0.14),
                    ("blue", 0.14),
                    ("exposure_ev", 0.02),
                    ("saturation", 0.06),
                    ("local_contrast", 0.080),
                    ("vignette", 0.19),
                ]
                if k in p
            ]
            if curve is not None:
                shifts = np.array([p[k] - params[k] for i, k in moving]) / (255 if channelwise else 1)
                return np.r_[data, shifts * 0.58, np.diff(shifts, 2) * 1.1, priors]
            return np.r_[data, priors]

        if not keys:
            return dict(params)
        fit = least_squares(
            error,
            [params[k] for k in keys],
            bounds=np.array([limits[k] for k in keys]).T,
            loss="soft_l1",
            f_scale=0.021,
            diff_step=1e-4,
        )
        return unpack(fit.x)

    variants = [("initial", []), ("global", active)]
    if model == "luminance_curve":
        variants += [
            ("local", [*active, "local_contrast"]),
            ("vignette", [*active, "local_contrast", "vignette"]),
        ]
    scores = {}
    for name, keys in variants:
        p = solve(keys)
        mae = 255 * np.abs(predict(p) - goal).mean(axis=1)
        scores[name] = {
            "parameters": coefficients(p),
            "fit_mae": float(mae[train].mean()),
            "holdout_mae": float(mae[~train].mean()),
            "chips_mae": mae.tolist(),
        }
    best = min(v["holdout_mae"] for v in scores.values())
    selected = next(k for k, v in scores.items() if v["holdout_mae"] <= best + options.get("tie_codes", 0.03))
    metrics = {
        "selected": selected,
        "units": "8-bit sRGB codes",
        "variants": scores,
        "chips": [{**r, "reference_rgb": (v * 255).tolist()} for r, v in zip(chips, goal)],
    }
    return {**cfg, **scores[selected]["parameters"]}, metrics


def fit_response_files(
    raw, reference, chips, initial, out, metrics, depth=None, short_edge=WORKING_SHORT_EDGE
):
    linear, ref, original = read_registered(raw, reference, short_edge)
    z = None if depth is None else read_depth(depth, original, linear.shape[1::-1])
    profile, report = fit_response(linear, ref, load_json(chips), load_profile(initial), depth=z)
    write_profile(out, profile)
    write_json(metrics, {**report, "size": linear.shape[1::-1]})

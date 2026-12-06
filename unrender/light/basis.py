"""Fit bounded multipliers of scene-linear one-light or parameter EXRs.

Bases are N×B×3 sampled linear RGB; target is N×3 display sRGB. Supplied
xyxy boxes are reduced to mean RGB before mixing. Signed difference bases
may have a fixed linear offset. An anchor expresses positive effective
multipliers as relative powers and a common exposure in stops.
"""

from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from unrender.camera.develop.io import WORKING_SHORT_EDGE, load_json, read_linear_frame, read_registered, srgb, write_json
from unrender.camera.develop.samples import reference_float, sample_boxes, train_mask


def fit_basis(
    bases_linear,
    target_srgb,
    samples,
    *,
    bounds,
    response=srgb,
    anchor=None,
    offset=0,
    initial=None,
    balance_bounds=None,
    clip_threshold=0.986,
    loss_scale=0.035,
):
    a = np.asarray(bases_linear, dtype=np.float64)
    goal = reference_float(np.asarray(target_srgb))
    if a.ndim != 3 or goal.shape != (a.shape[0], 3) or a.shape[-1] != 3 or len(samples) != len(goal):
        raise ValueError("Expected N×B×3 bases, N×3 targets and N split labels")
    train = train_mask(samples)
    n = a.shape[1]
    lower, upper = [np.broadcast_to(v, (n,)).tolist() for v in bounds]
    start = np.asarray(initial if initial is not None else np.clip(np.ones(n), lower, upper))
    if balance_bounds is not None:
        lower.extend(balance_bounds[0])
        upper.extend(balance_bounds[1])
        start = np.r_[start, 1.0, 1.0]

    def residual(p):
        rgb = offset + np.sum(a * p[:n, None], axis=1)
        if balance_bounds is not None:
            rgb *= [p[n], 1, p[n + 1]]
        difference = response(rgb) - goal
        if clip_threshold is not None:
            difference = np.where((goal > clip_threshold) & (difference > 0), 0, difference)
        return difference

    # A zero-power start on a bound gives TRF a tiny first step. Its relative
    # cost test can otherwise stop before an unlit source moves into range.
    on_bound = np.any(start == lower) or np.any(start == upper)
    fit = least_squares(
        lambda p: residual(p)[train].ravel(),
        start,
        bounds=(lower, upper),
        ftol=None if on_bound else 1e-8,
        loss="soft_l1",
        f_scale=loss_scale,
    )
    weights = fit.x[:n]
    solution = {"effective_multipliers": weights.tolist()}
    if balance_bounds is not None:
        solution["white_balance"] = [fit.x[n], 1.0, fit.x[n + 1]]
    if anchor is not None:
        if not 0 <= anchor < n or weights[anchor] <= 0:
            raise ValueError("The exposure anchor must identify a positive light multiplier")
        solution.update(
            powers=(weights / weights[anchor]).tolist(), exposure_ev=float(np.log2(weights[anchor]))
        )
    metrics = {}
    for name, p in [("initial", start), ("fitted", fit.x)]:
        err = residual(p)
        metrics[name] = {
            k: {
                "samples": int(m.sum()),
                "mae": float(np.abs(err[m]).mean()),
                "rmse": float(np.sqrt(np.mean(err[m] ** 2))),
            }
            for k, m in [("fit", train), ("holdout", ~train)]
        }
    return solution, metrics


def fit_basis_files(manifest, samples, bounds, out, short_edge=WORKING_SHORT_EDGE):
    """Manifest: views with reference, named bases and optional offset EXR; paths relative to manifest."""
    spec, regions, limits = map(load_json, (manifest, samples, bounds))
    root = Path(manifest).resolve().parent
    if not spec["views"] or not spec["views"][0]["bases"]:
        raise ValueError("A basis fit needs at least one view and one basis")
    view_names = [view.get("name") for view in spec["views"]]
    if len(set(view_names)) != len(view_names):
        raise ValueError("View names must be unique")
    names = list(spec["views"][0]["bases"])
    grids = []
    rows, goals, offsets, labels = [], [], [], []
    for view in spec["views"]:
        if set(view["bases"]) != set(names):
            raise ValueError("Every view must supply the same named bases")
        chips = [r for r in regions if r.get("view") == view.get("name")]
        if not chips:
            raise ValueError(f"No sample boxes for view {view.get('name')!r}")
        first = root / view["bases"][names[0]]
        image, ref, original = read_registered(first, root / view["reference"], short_edge)
        size = image.shape[1::-1]
        grids.append({"view": view.get("name"), "size": size})
        columns = [sample_boxes(image, chips, "mean")]
        for name in names[1:]:
            image, source_shape = read_linear_frame(root / view["bases"][name], short_edge, size)
            if source_shape != original:
                raise ValueError("Basis dimensions differ within a view")
            columns.append(sample_boxes(image, chips, "mean"))
        goals.append(sample_boxes(ref.astype(np.float64) / 255, chips, "mean"))
        if view.get("offset"):
            image, source_shape = read_linear_frame(root / view["offset"], short_edge, size)
            if source_shape != original:
                raise ValueError("Offset dimensions differ from bases")
            offsets.append(sample_boxes(image, chips, "mean"))
        else:
            offsets.append(np.zeros_like(columns[0]))
        rows.append(np.stack(columns, axis=1))
        labels.extend(chips)
    if len(regions) != len(labels):
        raise ValueError("Sample view names must match the manifest")
    anchor = limits.get("anchor")
    result, metrics = fit_basis(
        np.concatenate(rows),
        np.concatenate(goals),
        labels,
        bounds=(limits["lower"], limits["upper"]),
        offset=np.concatenate(offsets),
        anchor=names.index(anchor) if anchor is not None else None,
        initial=limits.get("initial"),
        balance_bounds=limits.get("balance_bounds"),
        clip_threshold=limits.get("clip_threshold", 0.986),
        loss_scale=limits.get("loss_scale", 0.035),
    )
    write_json(out, dict(names=names, grids=grids, anchor=anchor, **result, metrics=metrics))

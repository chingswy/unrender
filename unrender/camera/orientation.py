"""Fit a proper world-to-camera rotation to labelled parallel line segments.

K maps camera rays (+X right, +Y down, +Z forward) into image pixels with
top-left origin. World X/Y/Z are the columns of R. Segments are xyxy.
Residuals are signed endpoint-scale pixels, or VP distances for finite
vanishing points when requested. Translation and world scale are unobserved.
"""

from collections.abc import Mapping

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from unrender.camera.develop.io import load_json, write_json


def fit_orientation(segments_by_axis, K, initial_rotation, *, loss_scale=1.3):
    K, initial = (np.asarray(x, dtype=float) for x in (K, initial_rotation))
    if K.shape != (3, 3) or not np.isfinite(K).all() or np.linalg.matrix_rank(K) < 3:
        raise ValueError("Expected a nonsingular 3×3 intrinsic matrix")
    if (
        initial.shape != (3, 3)
        or not np.allclose(initial.T @ initial, np.eye(3), atol=1e-5)
        or not np.isclose(np.linalg.det(initial), 1, atol=1e-5)
    ):
        raise ValueError("Initial world-to-camera matrix must be a proper rotation")
    groups = {}
    for name, group in segments_by_axis.items():
        if name not in ("x", "y", "z"):
            raise ValueError(f"Unknown world axis {name!r}")
        if not isinstance(group, Mapping):
            group = {"segments": group}
        seg = np.array(group["segments"], dtype=float).reshape(-1, 4)
        mid = (seg[:, :2] + seg[:, 2:]) / 2
        d = seg[:, 2:] - seg[:, :2]
        length = np.linalg.norm(d, axis=1)
        if not len(seg) or not np.isfinite(seg).all() or np.any(length == 0):
            raise ValueError(f"Expected nonzero finite segments for {name}")
        normal = np.column_stack([-d[:, 1], d[:, 0]]) / length[:, None]
        weight = group.get("weight", 1)
        if "length_weight_px" in group:
            weight = weight * np.sqrt(length / group["length_weight_px"])
        mode = group.get("metric", "endpoint")
        if mode not in ("endpoint", "vp_distance"):
            raise ValueError(f"Unknown line residual {mode}")
        groups[name] = (mid, length, normal, weight, mode)
    if len(groups) < 2:
        raise ValueError("Orientation needs at least two distinct world axes")

    def errors(rot):
        vp = K @ rot
        residuals = {}
        for name, (mid, length, normal, weight, mode) in groups.items():
            v = vp[:, "xyz".index(name)]
            delta = v[:2] - mid * v[2]
            distance = np.sum(delta * normal, axis=1)
            if mode == "endpoint":
                distance *= length / np.maximum(np.linalg.norm(delta, axis=1), 1e-12)
            else:
                if abs(v[2]) < 1e-12:
                    raise ValueError("Use endpoint distances for a vanishing point at infinity")
                distance /= v[2]
            residuals[name] = distance
        return residuals

    def rotation(p):
        return Rotation.from_rotvec(p).as_matrix() @ initial

    def weighted(p):
        return np.concatenate([d * groups[k][3] for k, d in errors(rotation(p)).items()])

    result = least_squares(weighted, np.zeros(3), loss="soft_l1", f_scale=loss_scale)
    if np.linalg.matrix_rank(result.jac) < 3:
        raise ValueError("Line constraints do not determine all three rotation angles")
    rot = rotation(result.x)
    return rot, errors(rot)


def fit_orientation_files(lines, intrinsics, initial, out):
    K = np.array(load_json(intrinsics))
    rot, errors = fit_orientation(load_json(lines), K, load_json(initial))
    vanishing = K @ rot
    write_json(
        out,
        {
            "world_to_camera": rot.tolist(),
            "vanishing_points_homogeneous": {axis: vanishing[:, i].tolist() for i, axis in enumerate("xyz")},
            "residuals_px": {k: v.tolist() for k, v in errors.items()},
            "rms_px": {k: float(np.sqrt(np.mean(v**2))) for k, v in errors.items()},
        },
    )

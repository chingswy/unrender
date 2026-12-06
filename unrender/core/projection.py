"""Square-pixel perspective registration. Image coordinates address upright pixel centres."""
import numpy as np


def rays(spec, pixels):
    """World directions per unit of axial depth for (..., 2) pixel centres."""
    uv = np.asarray(pixels, dtype=float) + .5
    focal = spec['fx']
    local = np.stack(((uv[..., 0] - spec['cx']) / focal,
                      (spec['cy'] - uv[..., 1]) / focal, -np.ones(uv.shape[:-1])), axis=-1)
    return local @ np.asarray(spec['camera_to_world'])[:3, :3].T


def unproject(spec, pixels, depth):
    """World XYZ in metres at positive camera-axis depth, scalar or one depth per pixel."""
    origin = np.asarray(spec['camera_to_world'])[:3, 3]
    depth = np.asarray(depth, dtype=float)
    if np.any(depth <= 0):
        raise ValueError('Depth must be positive')
    return origin + rays(spec, pixels) * depth[..., None]


def project(spec, points):
    """Project world XYZ to pixel centres. Points behind the camera are invalid."""
    matrix = np.asarray(spec['camera_to_world'])
    local = (np.asarray(points) - matrix[:3, 3]) @ matrix[:3, :3]
    if np.any(local[..., 2] >= 0):
        raise ValueError('Projection requires points in front of the camera')
    xy = local[..., :2] / -local[..., 2, None]
    return xy * [spec['fx'], -spec['fx']] + [spec['cx'] - .5, spec['cy'] - .5]

"""Measure temporal brightness and RGB differences, and encode registered frames with a shared palette."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

from unrender.core.reference import align_rgb, as_rgb
from unrender.core.resolution import WORKING_SHORT_EDGE, working_size


def region_mean_flicker(gray_frames, masks):
    """Measure frame-to-frame jitter in named, fixed regions of a decoded shot.

    Supply at least three consecutive uint8 grayscale frames on the measurement
    grid and one nonempty boolean mask of that shape per region. Returns each
    mean trace, its signed second differences (centred on the interior frames),
    and their RMS in 8-bit grey levels. Frames may be streamed.
    """
    if not masks:
        raise ValueError("Supply at least one region mask")
    masks = {name: np.asarray(mask) for name, mask in masks.items()}
    shape = next(iter(masks.values())).shape
    for name, mask in masks.items():
        if mask.ndim != 2 or mask.shape != shape or mask.dtype != bool or not mask.any():
            raise ValueError(f"Region {name!r} needs a nonempty boolean mask on the common 2D grid")

    traces = {name: [] for name in masks}
    for frame in gray_frames:
        frame = np.asarray(frame)
        if frame.dtype != np.uint8 or frame.shape != shape:
            raise ValueError("Expected uint8 grayscale frames with the same shape as the masks")
        for name, mask in masks.items():
            traces[name].append(float(frame[mask].mean()))

    results = {}
    for name, trace in traces.items():
        if len(trace) < 3:
            raise ValueError("A second difference requires at least three frames")
        differences = np.diff(trace, n=2)
        results[name] = {
            "mean_gray": trace,
            "second_difference": differences.tolist(),
            "rms_second_difference": float(np.sqrt(np.mean(differences ** 2))),
        }
    return results


def temporal_difference(previous, current, *, previous_xy=None):
    """Absolute difference averaged over RGB, in 8-bit levels at each current pixel.

    Pass matching uint8 H×W×3 frames. For a moving camera, previous_xy[y,x]
    gives the corresponding (x,y) in the previous frame, in pixel-centre
    coordinates with top-left (0,0). Set occlusions to NaN. Missing or
    out-of-bounds correspondences return NaN and should be excluded from MAE.
    """
    previous, current = np.asarray(previous), np.asarray(current)
    if (previous.shape != current.shape or current.ndim != 3 or current.shape[-1] != 3
            or previous.dtype != np.uint8 or current.dtype != np.uint8):
        raise ValueError("Expected matching uint8 RGB frames")
    aligned = previous.astype(np.float32)
    if previous_xy is not None:
        xy = np.asarray(previous_xy, dtype=np.float32)
        h, w = current.shape[:2]
        if xy.shape != (h, w, 2):
            raise ValueError("Expected an H×W×2 map of previous-frame coordinates")
        x, y = xy[..., 0], xy[..., 1]
        valid = (x >= 0) & (x <= w-1) & (y >= 0) & (y <= h-1)
        aligned = cv2.remap(aligned, np.where(valid[..., None], xy, 0), None, cv2.INTER_LINEAR)
        aligned[~valid] = np.nan
    return np.abs(current - aligned).mean(axis=2)


def shared_palette(frames, seed=0):
    rgb = np.concatenate([np.asarray(frame).reshape(-1, 3) for frame in frames])
    r, g, b = (rgb.astype(np.int32) >> 3).T
    bins = r * 1024 + g * 32 + b
    counts = np.bincount(bins, minlength=32768)
    used = counts > 0
    colours = np.column_stack([
        np.bincount(bins, weights=channel, minlength=32768)[used] / counts[used]
        for channel in rgb.T
    ])
    # Preserve rare colours when allocating palette entries.
    weights = counts[used].astype(float) ** .72
    rng = np.random.default_rng(seed)
    centres = [colours[np.argmax(weights)]]
    nearest = np.full(len(colours), np.inf)
    for _ in range(min(256, len(colours)) - 1):
        nearest = np.minimum(nearest, np.square(colours - centres[-1]).sum(1))
        score = weights * nearest
        centres.append(colours[rng.choice(len(colours), p=score/score.sum())])
    centres = np.array(centres)
    for _ in range(36):
        group = cKDTree(centres).query(colours)[1]
        mass = np.bincount(group, weights=weights, minlength=len(centres))
        for channel in range(3):
            sums = np.bincount(group, weights=weights*colours[:, channel], minlength=len(centres))
            np.divide(sums, mass, out=centres[:, channel], where=mass>0)
    return np.uint8(centres.round())


def animation(frames, path, duration_ms, *, seed=0, short_edge=WORKING_SHORT_EDGE, notes=None):
    """Write a looping GIF of registered upright images, preserving pixel geometry. Duration is ms/frame."""
    frames = [as_rgb(frame) for frame in frames]
    if len(frames) < 2:
        raise ValueError("need at least two registered frames")
    size = frames[0].size if short_edge is None else working_size(frames[0].size, short_edge)
    if duration_ms < 10:
        raise ValueError("GIF frames require durations of at least 10 milliseconds")
    frames = [align_rgb(frame, frames[0].size, size, f"frame {i}", notes) for i, frame in enumerate(frames, 1)]
    thumbnails = []
    for frame in frames:
        thumb = frame.copy()
        thumb.thumbnail((1000, 1000), Image.Resampling.BOX)
        thumbnails.append(thumb)
    colours = shared_palette(thumbnails, seed=seed)
    table = colours.astype(np.float32)
    tree = cKDTree(table)
    noise = np.random.default_rng(37).random((128, 128))
    blue = noise - gaussian_filter(noise, .9, mode='wrap')
    threshold = blue.ravel().argsort().argsort().reshape(blue.shape) / blue.size
    sequence = []
    for frame in frames:
        rgb = np.asarray(frame)
        result = np.empty(rgb.shape[:2], dtype=np.uint8)
        for top in range(0, rgb.shape[0], 64):
            tile = rgb[top:top+64]
            rows, cols = np.indices(tile.shape[:2])
            rows += top
            candidates = tree.query(tile.reshape(-1, 3), k=min(4, len(table)))[1]
            candidates = candidates.reshape(*tile.shape[:2], -1)
            indices = candidates[:, :, 0]
            if len(table) > 1:
                base = table[indices]
                direction = table[candidates[:, :, 1:]] - base[:, :, None]
                residual = tile - base
                norm = np.square(direction).sum(3).clip(.01)
                fraction = np.clip((direction*residual[:, :, None]).sum(3)/norm, 0, 1)
                cost = np.square(residual[:, :, None] - fraction[:, :, :, None]*direction).sum(3)
                # Limit the visible grain from mixing two widely separated colours.
                cost += .12*fraction*(1-fraction)*norm
                best = cost.argmin(2)
                use_mix = threshold[rows % 128, cols % 128] < fraction[rows-top, cols, best]
                indices = np.where(use_mix, candidates[rows-top, cols, best+1], indices)
            result[top:top+64] = indices
        indexed = Image.fromarray(result)
        indexed.putpalette(colours.ravel().tolist())
        sequence.append(indexed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sequence[0].save(path, save_all=True, append_images=sequence[1:], duration=duration_ms,
                     loop=0, disposal=1, optimize=False)

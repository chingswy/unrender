"""Develop top-left scene-linear Rec.709 RGB into uint8 sRGB stills or video.

Profiles specify the response model, calibration widths in pixels and seed.
Each frame adds its zero-based index to the seed. Optional depth shares the
RGB pixel grid and uses the units of the lens calibration.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageCms

from . import channel, luminance, scatter
from .io import WORKING_SHORT_EDGE, encode_video, load_profile, read_depth, read_exr, read_linear_frame

__all__ = ["develop", "develop_frames", "develop_still", "encode_video", "load_profile", "read_exr"]


def develop(linear, profile, *, frame=0, seed=None, depth=None):
    if linear.dtype != np.float32 or linear.ndim != 3 or linear.shape[-1] != 3:
        raise ValueError("Expected float32 H×W×3 scene-linear RGB")
    if depth is not None and depth.shape != linear.shape[:2]:
        raise ValueError("Depth and RGB dimensions must match")
    seed = (profile.get("seed", 0) if seed is None else seed) + frame
    model = profile["model"]
    if model == "dual_exposure":
        return scatter.develop(linear, profile, seed, depth)
    if model == "channel_curve":
        return channel.develop(linear, profile, seed)
    if model == "luminance_curve":
        return luminance.develop(linear, profile, seed)
    raise ValueError(f"Unknown response model {model!r}")


def develop_still(source, out, profile, *, frame=0, depth=None, crop=None, short_edge=WORKING_SHORT_EDGE):
    """Write a working-size PNG; crop is half-open output xyxy. Use short_edge=None for source size."""
    cfg = profile if isinstance(profile, dict) else load_profile(profile)
    linear, original = read_linear_frame(source, short_edge, cfg.get("reference_size"))
    z = None if depth is None else read_depth(depth, original, linear.shape[1::-1])
    rgb = Image.fromarray(develop(linear, cfg, frame=frame, depth=z))
    if crop is not None:
        x, y, right, bottom = crop
        if not (0 <= x < right <= rgb.width and 0 <= y < bottom <= rgb.height):
            raise ValueError("Crop must lie within the developed frame")
        rgb = rgb.crop(crop)
    if cfg.get("opaque_alpha"):
        rgb = rgb.convert("RGBA")
    metadata = {}
    if cfg.get("embed_srgb"):
        metadata["icc_profile"] = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    rgb.save(out, format="PNG", **metadata)


def develop_frames(sources, out_dir, profile, *, depths=None, short_edge=WORKING_SHORT_EDGE):
    """Develop ordered RGB EXRs (and optional paired Z paths) to 0000.png onward; return frame count."""
    cfg = profile if isinstance(profile, dict) else load_profile(profile)
    sources = list(sources)
    depths = list(depths) if depths is not None else [None] * len(sources)
    if not sources or len(depths) != len(sources):
        raise ValueError("Supply at least one source and one depth entry per source")
    for index, (path, depth) in enumerate(zip(sources, depths)):
        develop_still(
            path, Path(out_dir) / f"{index:04}.png", cfg, frame=index, depth=depth, short_edge=short_edge
        )
    return len(sources)

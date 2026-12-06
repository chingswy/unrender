"""Develop linear Rec.709 RGB with a per-channel PCHIP curve in sRGB codes.

Optical sigmas scale from reference_width; ISP and grain sigmas are output
pixels. Returns upright uint8 RGB. Curve inputs may exceed display white.
"""

import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator

from .io import LUMA, srgb


def settings(profile):
    """Only the input/output knots are required. Unspecified optics and grain have zero gain."""
    return {
        "exposure_ev": 0,
        "white_balance": [1.0, 1.0, 1.0],
        "saturation": 1.0,
        "bloom_fraction": 0.0,
        "bloom_sigma_px": 0.0,
        "blur_sigma_px": 0.0,
        "sharpen_gain": 0.0,
        "sharpen_radius_px": 0.0,
        "chroma_sigma_px": 0.0,
        "shadow_white_code": 255.0,
        "fine_grain": 0.0,
        "shadow_grain": 0.0,
        "grain_bands": [],
        **profile,
    }


def tone(linear, cfg):
    gains = np.float32(2 ** cfg["exposure_ev"]) * np.asarray(cfg["white_balance"], np.float32)
    knots = cfg["input_codes"]
    curve = PchipInterpolator(knots, cfg["output_codes"])
    codes = np.linspace(0, knots[-1], 8193)
    return np.interp(255 * srgb(linear * gains), codes, curve(codes)).astype(np.float32)


def blur(value, sigma):
    return cv2.GaussianBlur(value, (0, 0), sigma) if sigma > 0 else value


def optics(linear, cfg):
    scale = linear.shape[1] / cfg.get("reference_width", linear.shape[1])
    fraction = cfg["bloom_fraction"]
    halo = blur(linear, cfg["bloom_sigma_px"] * scale)
    return blur((1 - fraction) * linear + fraction * halo, cfg["blur_sigma_px"] * scale)


def develop(linear, cfg, seed):
    cfg = settings(cfg)
    codes = tone(optics(linear, cfg), cfg)
    y = codes @ LUMA
    detail = y - blur(y, cfg["sharpen_radius_px"])
    chroma = blur(codes - y[..., None], cfg["chroma_sigma_px"])
    sharp = (y + cfg["sharpen_gain"] * detail)[..., None] + chroma
    luma = (sharp @ LUMA)[..., None]
    codes = luma + cfg["saturation"] * (sharp - luma)

    rng = np.random.default_rng(seed)
    shade = np.clip(1 - (codes @ LUMA) / cfg["shadow_white_code"], 0, 1)
    field = (cfg["fine_grain"] + cfg["shadow_grain"] * shade) * rng.standard_normal(y.shape, dtype=np.float32)
    for sigma, amplitude in cfg["grain_bands"]:
        noise = blur(rng.standard_normal(y.shape, dtype=np.float32), sigma)
        field += amplitude * ((noise - noise.mean()) / max(float(noise.std()), 1e-6))
    return np.floor(np.clip(codes + field[..., None], 0, 255) + 0.5).astype(np.uint8)

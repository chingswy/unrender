"""Develop Rec.709 radiance with a piecewise sRGB luminance curve.

Input is upright H×W×3 linear RGB. Optical and detail radii scale from
reference_width in pixels. Noise sigma is in 8-bit codes; output is uint8 RGB.
"""

import cv2
import numpy as np

from .io import LUMA, jpeg_roundtrip, srgb


def radius2(h, w):
    xx = (np.arange(w, dtype=np.float32) + 0.5 - w / 2) / (w / 2)
    yy = (np.arange(h, dtype=np.float32) + 0.5 - h / 2) / (w / 2)
    return (xx[None, :] ** 2 + yy[:, None] ** 2) / (1 + (h / w) ** 2)


def optics(linear, cfg):
    h, w = linear.shape[:2]
    if cfg["bloom_fraction"]:
        # Scatter a fraction of bright radiance into adjacent pixels. The
        # source and its halo follow the light when the camera moves.
        peak = linear.max(axis=2)
        bright = (
            linear * (np.maximum(0, peak - cfg["bloom_threshold"]) / np.maximum(peak, 0.0001))[:, :, None]
        )
        spread = cv2.GaussianBlur(
            bright, (0, 0), max(0.2, cfg["bloom_sigma_px"] * w / cfg["reference_width"])
        )
        linear = linear + cfg["bloom_fraction"] * (spread - bright)
    linear = linear * (1 - cfg["vignette"] * radius2(h, w))[:, :, None]
    return linear


def surround(luminance, cfg):
    h, w = luminance.shape
    width = cfg["surround_width"]
    small = cv2.resize(luminance, (width, max(1, round(width * h / w))), interpolation=cv2.INTER_AREA)
    field = cv2.GaussianBlur(small, (0, 0), cfg["surround_sigma_px"])
    return cv2.resize(field, (w, h), interpolation=cv2.INTER_LINEAR)


def colour(rgb, field, cfg):
    """A monotone luminance response, local adaptation and a common chroma gain."""
    y = rgb @ LUMA
    new_y = np.interp(y, cfg["curve_in"], cfg["curve_out"]).astype("float32")
    # Attenuate local adaptation at black and white to protect both endpoints.
    envelope = np.clip(4 * y * (1 - y), 0, 1)
    new_y += cfg["local_contrast"] * envelope * (y - field)
    return new_y[..., None] + cfg["saturation"] * (rgb - y[..., None])


def develop(linear, cfg, seed):
    scale = linear.shape[1] / cfg["reference_width"]
    rgb = srgb(
        optics(linear, cfg) * (np.float32(2 ** cfg.get("exposure_ev", 0)) * np.float32(cfg["white_balance"]))
    )
    rgb = colour(rgb, surround(rgb @ LUMA, cfg), cfg)
    return finish(rgb, cfg, scale, seed)


def finish(rgb, cfg, scale, seed, sensor_radius2=None):
    h, w = rgb.shape[:2]
    y = rgb @ LUMA
    if cfg["blur_sigma_px"] * scale > 0.18:
        rgb = cv2.GaussianBlur(rgb, (0, 0), cfg["blur_sigma_px"] * scale)
        y = rgb @ LUMA
    if cfg["sharpen_radius_px"] * scale > 0.18:
        soft = cv2.GaussianBlur(y, (0, 0), cfg["sharpen_radius_px"] * scale)
        detail = np.clip(y - soft, -cfg["detail_limit"], cfg["detail_limit"])
        # Shadow edges retain more denoising; resolved highlight edges receive
        # the larger local gain seen on the diffuser and the lit duvet outline.
        diameter = max(1, 2 * round(cfg["peak_radius_px"] * scale) + 1)
        peak = cv2.dilate(y, np.ones((diameter, diameter), np.uint8))
        gain = cfg["sharpen_gain"] + cfg["highlight_sharpen"] * np.clip(
            (peak - cfg["highlight_start"]) / cfg["highlight_span"], 0, 1
        )
        rgb = rgb + (gain * detail)[..., None]
    if cfg["texture_gain"] and cfg["texture_sigmas_px"][1] * scale > 0.2:
        texture = cv2.GaussianBlur(
            y, (0, 0), max(0.2, cfg["texture_sigmas_px"][0] * scale)
        ) - cv2.GaussianBlur(y, (0, 0), cfg["texture_sigmas_px"][1] * scale)
        # Enhancement of small, low-contrast features rolls off at strong steps.
        rgb += (cfg["texture_gain"] * texture * np.exp(-np.square(texture / cfg["texture_limit"])))[..., None]
    # Roll off each bright channel before quantization; a blue emitter
    # can exhaust its blue headroom while luminance is still below white.
    if cfg.get("channel_shoulder_gain", 0):
        rgb -= cfg["channel_shoulder_gain"] * np.maximum(0, rgb - cfg["channel_shoulder_start"])
    # Noise is measured in display levels. Scaling approximates averaging
    # native photosites when the walk is delivered at a smaller resolution.
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((h, w), dtype=np.float32)
    sigma = np.interp(y, cfg["noise_y"], cfg["noise_sigma"]).astype("float32")
    # Residual shading compensation raises edge noise even when the
    # corrected flat-field mean is uniform.
    if sensor_radius2 is None:
        sensor_radius2 = radius2(h, w)
    sigma *= 1 + cfg.get("noise_radial_gain", 0) * sensor_radius2
    rgb = rgb + (white * sigma * min(1, scale) / 255)[..., None]
    if cfg["chroma_noise"] and scale > 0.4:
        for channel in (0, 2):
            opponent = rng.standard_normal((h, w), dtype=np.float32)
            opponent = cv2.GaussianBlur(opponent, (0, 0), max(0.3, cfg["chroma_sigma_px"] * scale))
            chroma = cfg["chroma_noise"] + cfg.get("chroma_radial_gain", 0) * sensor_radius2
            opponent *= chroma * min(1, scale) / 255
            rgb[:, :, channel] += opponent
            rgb[:, :, 1] -= (LUMA[channel] / LUMA[1]) * opponent
    encoded = np.rint(np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    # Use the source export's luminance/chrominance quantizers and 4:2:0.
    # At reduced resolution the JPEG artifacts average out with the pixels.
    if cfg.get("jpeg_tables") and scale >= cfg.get("jpeg_min_scale", 0):
        encoded = jpeg_roundtrip(encoded, cfg["jpeg_tables"], cfg.get("jpeg_subsampling", 2))
    return encoded

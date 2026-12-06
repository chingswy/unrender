"""Develop a dual-exposure, forward-scattering lens model to uint8 sRGB.

Input is upright scene-linear RGB, plus optional registered depth in the
profile's distance units. Lobe radii are pixels at reference_width; the
density map is a lens-fixed, single-channel 8-bit or 16-bit coverage image.
"""

import cv2
import numpy as np

from .io import LUMA, jpeg_roundtrip, srgb


def gaussian(image, sigma):
    """Filter broad lobes on a Gaussian pyramid, preserving the source border."""
    if sigma <= 0.18:
        return image
    if sigma < 7:
        return cv2.GaussianBlur(image, (0, 0), sigma, borderType=cv2.BORDER_REFLECT)
    small = gaussian(cv2.pyrDown(image), np.sqrt(sigma * sigma - 1) * 0.5)
    return cv2.resize(small, image.shape[1::-1], interpolation=cv2.INTER_LINEAR)


def scatter_source(rgb, limit, crosstalk):
    peak = np.max(rgb, axis=2)
    scale = (1 - np.exp(-peak / limit)) * limit / np.maximum(peak, 1e-6)
    src = rgb * scale[..., None]
    green = np.maximum(src[..., 1] - np.maximum(src[..., 0], src[..., 2]), 0)
    src[..., 0] += crosstalk[0] * green
    src[..., 2] += crosstalk[1] * green
    return src


def direct_response(rgb, cfg, scale, sigmas):
    knee = cfg["direct_knee"]
    diffuse = np.minimum(rgb, knee)
    bright = np.maximum(np.minimum(rgb, cfg["direct_white"]) - knee, 0)
    return gaussian(diffuse, sigmas[0] * scale) + gaussian(bright, sigmas[1] * scale)


def ramp(value, start, span):
    return np.clip((value - start) / span, 0, 1)


def neutral_shoulder_bases(flux, depth, cfg, scale):
    width = flux.shape[1]
    field = abs((np.arange(width, dtype="f") + 0.5) / width - 0.5)
    outer = ramp(field, *cfg["outer_field"])
    near = ramp(depth, *cfg["near_depth"])
    for energy in (flux * (1 - outer) * near, flux * (1 - outer) * (1 - near), flux * outer):
        for radius, offsets in cfg["shoulder_lobes"]:
            lobe = gaussian(energy, radius * scale)
            yield lobe
            for offset in offsets:
                matrix = np.float32([[1, 0, offset * scale], [0, 1, 0]])
                yield cv2.warpAffine(lobe, matrix, lobe.shape[1::-1], borderMode=cv2.BORDER_REFLECT)


def green_aperture(halo, src, cfg, scale):
    excess = np.maximum(src[..., 1] - np.maximum(src[..., 0], src[..., 2]) - cfg["threshold"], 0)
    radius = cfg["radius"] * scale
    half = int(np.ceil(radius + cfg["padding"] * scale))
    y, x = np.ogrid[-half : half + 1, -half : half + 1]
    kernel = np.clip(0.5 + (radius - np.hypot(x, y)) / (cfg["softness"] * scale), 0, 1).astype("f")
    aperture = cv2.filter2D(excess, -1, kernel / kernel.sum(), borderType=cv2.BORDER_REFLECT)
    halo[..., 1] += cfg["gain"] * aperture - cfg["subtract_gain"] * gaussian(
        excess, cfg["subtract_radius"] * scale
    )
    annulus = np.maximum(aperture - gaussian(excess, cfg["annulus_radius"] * scale), 0)
    halo[..., 0] -= cfg["annulus_rb"][0] * annulus
    halo[..., 2] -= cfg["annulus_rb"][1] * annulus


def depth_response(rgb, src, depth, neutral, direct, halo, cfg, scale):
    d = cfg["depth_response"]
    flux = np.maximum(src.min(2) - d["shoulder_threshold"], 0) * ramp(depth, *d["shoulder_depth"])
    bases = neutral_shoulder_bases(flux, depth, d, scale)
    for lobe, weights in zip(bases, d["shoulder_rgb"], strict=True):
        halo += lobe[..., None] * np.asarray(weights, dtype="f")

    near = neutral * ramp(depth, *d["fringe_depth"])
    broad, narrow = d["fringe_radii"]
    skirt = np.maximum(gaussian(near, broad * scale) - gaussian(near, narrow * scale), 0)
    halo += skirt[..., None] * np.asarray(d["fringe_rgb"], dtype="f")

    start, slope, cap = d["path_rise"]
    path_scatter = np.clip((depth - start) * slope, 0, cap)
    path_scatter += ramp(depth, *d["far_depth"]) * d["far_gain"]
    energy = np.maximum(src.min(2) - d["path_threshold"], 0) * path_scatter
    halo += gaussian(energy, d["path_sigma"] * scale)[..., None]
    red = np.maximum(src[..., 0] - np.maximum(src[..., 1], src[..., 2]) - d["red_threshold"], 0)
    red *= ramp(depth, *d["red_depth"])
    skirt = sum(gain * gaussian(red, radius * scale) for radius, gain in d["red_lobes"])
    halo += skirt[..., None] * np.asarray(d["red_rgb"], dtype="f")

    path = ramp(depth, *d["veil_depth"])
    radiance = np.maximum(src - d["veil_threshold"], 0) * path[..., None]
    green = np.maximum(radiance[..., 1] - np.maximum(radiance[..., 0], radiance[..., 2]), 0)
    radiance[..., 1] -= d["veil_green_subtract"] * green
    halo += d["veil_gain"] * sum(
        gain * gaussian(radiance, radius * scale) for radius, gain in d["veil_lobes"]
    )
    halo += (
        d["veil_green_gain"]
        * gaussian(green, d["veil_green_sigma"] * scale)[..., None]
        * np.asarray(d["veil_green_rgb"], dtype="f")
    )

    focus = ramp(depth, *d["focus_depth"])
    focus = gaussian(focus * focus * (3 - 2 * focus), d["focus_sigma"] * scale)
    mid = ramp(depth, *d["mid_depth"])
    short = direct_response(rgb, cfg, scale, d["mid_sigmas"])
    direct += (short - direct) * (d["mid_gain"] * mid[..., None])
    direct += (direct_response(rgb, cfg, scale, d["far_sigmas"]) - direct) * focus[..., None]


def lens(rgb, cfg, depth=None):
    h, w = rgb.shape[:2]
    scale = w / cfg["reference_width"]
    src = scatter_source(rgb, cfg["scatter_knee"], cfg["scatter_green_cross"])
    halo = np.zeros_like(rgb)
    for radius, weight in zip(cfg["radii_px"], cfg["scatter_weights"], strict=True):
        halo += weight * gaussian(src, radius * scale)
    if cfg.get("green_aperture"):
        green_aperture(halo, src, cfg["green_aperture"], scale)
    if cfg.get("deposit_scatter"):
        density = cv2.imread(str(cfg["density_map"]), cv2.IMREAD_UNCHANGED)
        if density is None or density.ndim != 2 or density.dtype not in (np.uint8, np.uint16):
            raise ValueError(f"Expected 8-bit or 16-bit grayscale coverage at {cfg['density_map']}")
        coverage = cv2.resize(density.astype("f") / np.iinfo(density.dtype).max, (w, h), interpolation=cv2.INTER_LINEAR)
        lit = src * coverage[..., None]
        halo += cfg["deposit_scatter"] * sum(
            gain * gaussian(lit, radius * scale) for radius, gain in cfg["deposit_lobes"]
        )
    neutral = np.maximum(src.min(2) - cfg["neutral_threshold"], 0)
    core = cfg["core_gain"] * gaussian(neutral, cfg["core_sigma"] * scale)
    halo += core[..., None] * np.asarray(cfg["core_rgb"], dtype="f")
    direct = direct_response(rgb, cfg, scale, cfg["direct_sigmas"])
    if depth is not None and cfg.get("depth_response"):
        depth_response(rgb, src, depth, neutral, direct, halo, cfg, scale)
    img = direct * (1 - sum(cfg["scatter_weights"])) + halo
    y, x = np.indices((h, w), dtype="f")
    dx, dy = x - (w - 1) * 0.5, y - (h - 1) * 0.5
    rad = max(float(np.hypot((w - 1) * 0.5, (h - 1) * 0.5)), 1e-6)
    r2 = (dx**2 + dy**2) / (rad * rad)
    for ch, offset in zip((0, 2), cfg["corner_offsets_rb"], strict=True):
        k = offset * scale / rad
        img[..., ch] = cv2.remap(
            img[..., ch], x + dx * k, y + dy * k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
        )
    return img, r2


def tone(img, r2, base, cfg):
    a, b = cfg["vignette_terms"]
    gain = 2 ** (
        cfg["exposure_ev"]
        - cfg["vignette_ev"] * (a * r2 + b * r2**2)
        - cfg["local_strength"] * (base - float(np.log2(cfg["middle_gray"])))
    )
    img = img * gain[..., None] * np.asarray(cfg["white_balance"], np.float32)
    knee = cfg["shoulder"]
    hi = np.maximum(img - knee, 0)
    img = np.minimum(img, knee) + hi / (1 + hi * (1 / (1 - knee) - 1 / (cfg["highlight_white"] - knee)))
    return (img + cfg["black_lift"]).clip(0, 1)


def develop(rgb, cfg, seed, depth=None):
    h, w = rgb.shape[:2]
    s = w / cfg["reference_width"]
    img, r2 = lens(np.maximum(rgb, 0), cfg, depth)
    base = gaussian(
        np.log2(np.maximum(img @ LUMA, 1e-4)).clip(*cfg["local_log_range"]), cfg["local_radius_px"] * s
    )
    rng = np.random.default_rng(seed)
    var = np.maximum(img @ LUMA, 0) * cfg["shot_noise"] ** 2 + cfg["read_noise"] ** 2
    n = rng.standard_normal((h, w), dtype="f")
    amin, radius = cfg["luma_noise_sigma"]
    fine, soft = cfg["luma_noise_mix"]
    lum = fine * n + soft * gaussian(n, max(amin, radius * s))
    amp = np.sqrt(var) * min(1, s / cfg["sensor_scale"])
    lum *= cfg["luma_noise_gain"]
    img += (amp * lum)[..., None]
    amin, radius = cfg["chroma_noise_sigma"]
    for c in range(3):
        n = gaussian(rng.standard_normal((h, w), dtype="f"), max(amin, radius * s))
        img[..., c] += cfg["chroma_noise"] * amp * n

    mapped = tone(img, r2, base, cfg)
    y = mapped @ LUMA
    detail = y - gaussian(y, cfg["sharpen_radius_px"] * s)
    low, low_span, high, high_span = cfg["sharpen_gate"]
    gate = ramp(y, low, low_span) * ramp(y, high, -high_span)
    mapped += (cfg["sharpen"] * gate * detail)[..., None]
    display = srgb(mapped) * 255
    if profile := cfg.get("colour_correction"):
        neutral = display @ LUMA
        offsets = np.asarray(profile["neutral_offset"])
        for c in range(3):
            display[..., c] += np.interp(neutral, profile["code_knots"], offsets[:, c])
        green = np.maximum(display[..., 1] - np.maximum(display[..., 0], display[..., 2]), 0)
        display += green[..., None] * np.asarray(profile["green_correction"], dtype="f")
    grain = np.zeros((h, w), dtype="f")
    for sigma, amplitude in cfg.get("grain_bands", []):
        n = gaussian(
            rng.standard_normal((h, w), dtype="f"),
            max(cfg["grain_min_sigma"], sigma * s / cfg["sensor_scale"]),
        )
        grain += n * (amplitude / max(float(n.std()), 1e-6))
    if cfg.get("grain_bands"):
        display += (grain * min(1.0, s / cfg["grain_scale"]))[..., None]
    u8 = np.uint8(np.clip(display + 0.5, 0, 255))
    return (
        jpeg_roundtrip(u8, cfg["jpeg_tables"], cfg.get("jpeg_subsampling", 2))
        if cfg.get("jpeg_tables")
        else u8
    )

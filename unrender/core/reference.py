"""Read photos in upright pixel order and return Pillow RGB in the sRGB display space."""

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

from .resolution import WORKING_SHORT_EDGE, check_alignment, working_size


def reference_rgb(path, *, untagged_space="sRGB", short_edge=WORKING_SHORT_EDGE):
    """Use embedded ICC first. For an untagged photo supply sRGB or an ICC file."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
    embedded = image.info.get("icc_profile")
    if not embedded and untagged_space == "sRGB":
        rgb = image.convert("RGB")
    else:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(embedded) if embedded else str(untagged_space))
        if image.mode == "P":
            image = image.convert("RGB")
        rgb = ImageCms.profileToProfile(image, profile, ImageCms.createProfile("sRGB"), outputMode="RGB")
    if short_edge is None:
        return rgb
    return rgb.resize(working_size(rgb.size, short_edge), Image.Resampling.LANCZOS)


def as_rgb(image):
    """Paths are managed photos. In-memory RGB images/arrays are already upright sRGB."""
    if isinstance(image, (str, Path)):
        return reference_rgb(image, short_edge=None)
    if isinstance(image, Image.Image):
        return image if image.mode == "RGB" else image.convert("RGB")
    return Image.fromarray(np.asarray(image)).convert("RGB")


def align_rgb(image, reference_size, size, name, notes=None):
    """Validate upright RGB against the first image, then sample directly onto the chosen grid."""
    check_alignment(image.size, reference_size, size, "Lanczos", name, notes)
    return image if image.size == size else image.resize(size, Image.Resampling.LANCZOS)


def registered(reference, render, *, short_edge=WORKING_SHORT_EDGE, notes=None):
    """Return RGB arrays on the working reference grid. Use short_edge=None for source-pixel analysis."""
    a, b = as_rgb(reference), as_rgb(render)
    size = a.size if short_edge is None else working_size(a.size, short_edge)
    return (np.asarray(align_rgb(a, a.size, size, "reference", notes)),
            np.asarray(align_rgb(b, a.size, size, "render", notes)))

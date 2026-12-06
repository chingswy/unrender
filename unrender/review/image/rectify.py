"""Warp upright RGB onto a plane of (width,height) pixels. Homography maps destination pixel centres to source centres."""

import cv2
import numpy as np

from unrender.core.reference import as_rgb


def quad_homography(quad, size_px):
    """Source corners in top-left, top-right, bottom-right, bottom-left order."""
    w, h = size_px
    if min(w, h) < 2:
        raise ValueError("four-corner maps need at least two pixel centres per axis")
    corners = np.float32([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]])
    return cv2.getPerspectiveTransform(corners, np.float32(quad))


def rectify(image, H_rect_to_source, size_px):
    """Return RGB uint8 and uint8 support (255 inside the source). Occluders are included."""
    source = np.asarray(as_rgb(image))
    h = np.asarray(H_rect_to_source, dtype=float)
    if h.shape != (3, 3) or not np.isfinite(h).all() or np.linalg.matrix_rank(h) != 3:
        raise ValueError("expected a finite nonsingular 3x3 rectified-to-source homography")
    if len(size_px) != 2 or min(size_px) < 1:
        raise ValueError("expected positive width and height")
    rgb = cv2.warpPerspective(source, h, tuple(size_px), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    support = cv2.warpPerspective(np.full(source.shape[:2], 255, np.uint8), h, tuple(size_px),
                                  flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP)
    return rgb, support


def rectify_plane(image, plane):
    """Accept a saved metric plane record or {size, quad}. Return RGBA and the replayable plane record."""
    size = plane["size"]
    matrix = plane.get("rect_pixel_to_native_source_pixel")
    if matrix is None:
        matrix = quad_homography(plane["quad"], size).tolist()
    rgb, valid = rectify(image, matrix, size)
    return np.dstack((rgb, valid)), {**plane, "rect_pixel_to_native_source_pixel": matrix}
